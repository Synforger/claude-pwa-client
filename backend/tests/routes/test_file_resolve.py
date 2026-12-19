"""`GET /file/resolve`: a path written without its start in a tab's reply becomes the file it names, searched upward from the
tab's tier folder, and is never a way to reach a place `/file` would refuse."""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient


@pytest.fixture
def home(tmp_path, monkeypatch):
    """The home folder of the test: the agent folder lives under it, so what is above the agent is inside it too."""
    import backend.routes.file_resolve as file_resolve  # noqa: PLC0415
    monkeypatch.setattr(file_resolve, "HOME", tmp_path.resolve())
    return tmp_path.resolve()


@pytest.fixture
def client(a_tab, home):
    import backend.routes.file_resolve as file_resolve  # noqa: PLC0415
    app = FastAPI()
    app.include_router(file_resolve.router)
    return TestClient(app)


def ask(client, tab, path):
    return client.get("/file/resolve", params={"path": path, "session_id": tab.id})


def test_a_path_from_the_agent_root_is_found_from_a_tier_folder(client, a_tab, agent_folder, monkeypatch):
    tier = agent_folder / "tiers" / "AP"
    (tier / "plans").mkdir(parents=True)
    (agent_folder / "tiers" / "AP" / "plans" / "x.md").write_text("x")
    a_tab.tier = "AP"
    monkeypatch.setattr("backend.terminal.tab_memo.tab_tier", lambda sid: "AP")
    monkeypatch.setattr("backend.terminal.tab_memo.tier_path", lambda folder, tier_name: folder / "tiers" / tier_name)
    assert ask(client, a_tab, "tiers/AP/plans/x.md").json() == {"path": str(tier / "plans" / "x.md")}


def test_the_nearest_folder_that_holds_the_path_wins(client, a_tab, agent_folder):
    (agent_folder / "docs").mkdir()
    (agent_folder / "docs" / "a.md").write_text("root")
    assert ask(client, a_tab, "docs/a.md").json() == {"path": str(agent_folder / "docs" / "a.md")}
    assert ask(client, a_tab, "./docs/a.md").json() == {"path": str(agent_folder / "docs" / "a.md")}


def test_a_folder_is_resolved_like_a_file(client, a_tab, agent_folder):
    (agent_folder / "docs" / "guide").mkdir(parents=True)
    assert ask(client, a_tab, "docs/guide").json() == {"path": str(agent_folder / "docs" / "guide")}
    assert ask(client, a_tab, "fix/d-units").json() == {"path": None}


def test_a_path_that_is_nowhere_is_null(client, a_tab):
    assert ask(client, a_tab, "and/or.md").json() == {"path": None}


@pytest.mark.parametrize("written", ["/etc/hosts", "~/x.md", "../../../../../../../../etc/hosts", ""])
def test_a_full_path_or_a_way_out_of_home_is_not_resolved(client, a_tab, written):
    assert ask(client, a_tab, written).json() == {"path": None}


def test_a_secret_path_is_not_resolved(client, a_tab, home):
    (home / ".ssh").mkdir()
    (home / ".ssh" / "id_rsa").write_text("secret")
    assert ask(client, a_tab, ".ssh/id_rsa").json() == {"path": None}


def test_an_unknown_tab_is_404(client):
    assert client.get("/file/resolve", params={"path": "a/b.md", "session_id": "ses_nope"}).status_code == 404
