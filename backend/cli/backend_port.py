"""The port the backend listens on, as a command outside its process finds it: `PWA_PORT`, else the port a LaunchAgent
of this checkout starts the backend on, else the `PORT` of the checkout's `.env`, else the default. Called by `tabs.py`
and `retier.py`; it imports the standard library and `retier_service` only, since `tabs` runs on a bare python3.
"""

from __future__ import annotations

import os

from backend.cli import retier_service

#: The backend's port when nothing names one
DEFAULT_PORT = 8765


def backend_port() -> int:
    """The backend's port for the environment this process runs in."""
    if os.environ.get("PWA_PORT", "").isdigit():
        return int(os.environ["PWA_PORT"])
    for agent in retier_service.backend_agents():
        if agent.port:
            return agent.port
    return _env_file_port() or DEFAULT_PORT


def _env_file_port() -> int | None:
    env_file = retier_service.REPO_ROOT / ".env"
    for line in env_file.read_text(encoding="utf-8").splitlines() if env_file.is_file() else []:
        name, _, value = line.partition("=")
        if name.strip() == "PORT" and value.strip().isdigit():
            return int(value.strip())
    return None
