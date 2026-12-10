"""Only `tiers/<A>/tiers/<B>` is a tier (= `backend/terminal/tier.py`): a folder of an agent named any other way, as in
`projects/<A>/subprojects/<B>`, gets no tab, and `tabs open` refuses it."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

import backend._common.config as config_mod
from backend.routes import tier_tabs as routes
from backend.tier_tabs import record, tier_tabs

#: Folders of the sample that are no tiers: named another way from the top, or from somewhere below a tier
NO_TIERS = ("projects/B", "projects/B/subprojects/T", "projects/B/tiers/X", "tiers/A/subprojects/Y",
            "tiers/A/projects/Z")


@pytest.fixture
def agent(tmp_path) -> Path:
    folder = tmp_path / "agents" / "main"
    for rel in ("tiers/A/tiers/S", *NO_TIERS):
        (folder / rel).mkdir(parents=True)
    return folder


@pytest.fixture
def configured(monkeypatch, tmp_path, isolated_state, agent) -> None:
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"uploads_tmp": str(tmp_path / "uploads"), "agents": {
        "agent_a": {"cwd": str(agent), "display_name": "MAIN", "launch_alias": "main", "launcher": True,
                    "tier_tabs": True}}}))
    monkeypatch.setattr(config_mod, "CONFIG_PATH", path)
    config_mod.get_config.cache_clear()
    monkeypatch.setattr(record, "TIER_TABS_PATH", tmp_path / "data" / "tier_tabs.json")


def open_tier(agent: Path, tier: str):
    """What `tabs open <tier>` asks the backend."""
    door = FastAPI()
    door.include_router(routes.router)
    client = TestClient(door, client=("127.0.0.1", 50000))
    return client.post("/tier-tabs", data={"agent_dir": str(agent), "tier": tier})


def test_only_the_folders_named_tiers_are_tiers(agent):
    assert tier_tabs.folder_tiers(agent) == ["normal", "tiers/A", "tiers/A/tiers/S"]


def test_no_tab_is_placed_for_a_folder_that_is_no_tier(configured, isolated_state):
    placed = tier_tabs.place_new_tiers()
    assert [isolated_state.sessions_meta[sid].title for sid in placed] == ["MAIN", "A", "A・S"]


def test_tabs_open_places_a_tier(configured, agent):
    opened = open_tier(agent, "tiers/A/tiers/S")
    assert (opened.status_code, opened.json()["title"]) == (200, "A・S")


@pytest.mark.parametrize("folder", [*NO_TIERS, "tiers"])
def test_tabs_open_refuses_a_folder_that_is_no_tier(configured, agent, folder):
    refused = open_tier(agent, folder)
    assert (refused.status_code, refused.json()["detail"]["code"]) == (400, "tier_tab_unknown_tier")
