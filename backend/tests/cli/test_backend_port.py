"""`backend_port` (= backend/cli/backend_port.py): the order PWA_PORT, a LaunchAgent of this checkout, the checkout's
`.env`, the default, for a `tabs` run outside a tab where `PWA_PORT` is not set."""
import plistlib
from pathlib import Path

import pytest

from backend.cli import backend_port as module
from backend.cli import retier_service


@pytest.fixture
def stage(tmp_path: Path, monkeypatch):
    agents = tmp_path / "LaunchAgents"
    agents.mkdir()
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    monkeypatch.delenv("PWA_PORT", raising=False)
    monkeypatch.setattr(retier_service, "LAUNCH_AGENTS_DIR", agents)
    monkeypatch.setattr(retier_service, "REPO_ROOT", checkout.resolve())
    return agents, checkout


def write_agent(agents: Path, checkout: Path, port: int, *, folder: Path | None = None) -> None:
    content = {"Label": f"fake.backend.{port}", "WorkingDirectory": str(folder or checkout),
               "ProgramArguments": ["python", "-m", "uvicorn", "backend.main:app", "--port", str(port)]}
    (agents / f"fake.backend.{port}.plist").write_bytes(plistlib.dumps(content))


def test_pwa_port_wins(stage, monkeypatch):
    agents, checkout = stage
    write_agent(agents, checkout, 8766)
    (checkout / ".env").write_text("PORT=8767\n", encoding="utf-8")
    monkeypatch.setenv("PWA_PORT", "9000")
    assert module.backend_port() == 9000


def test_launch_agent_port_without_pwa_port(stage):
    agents, checkout = stage
    write_agent(agents, checkout, 8766)
    (checkout / ".env").write_text("PORT=8767\n", encoding="utf-8")
    assert module.backend_port() == 8766


def test_launch_agent_of_another_checkout_is_ignored(stage, tmp_path):
    agents, checkout = stage
    write_agent(agents, checkout, 8766, folder=tmp_path / "elsewhere")
    (checkout / ".env").write_text("OTHER=1\nPORT=8767\n", encoding="utf-8")
    assert module.backend_port() == 8767


def test_default_when_nothing_names_a_port(stage):
    assert module.backend_port() == module.DEFAULT_PORT == 8765
