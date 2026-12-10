"""The two forms of a tier (= `backend/terminal/tier.py`): `tiers/<A>/tiers/<B>` and `projects/<A>/subprojects/<B>`.
An agent's folders in either form give the same tiers, the same tier above each, the same tab names, the same accounts
and pages; a path that mixes the two is no tier."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

import backend._common.config as config_mod
from backend._common.state import register_session
from backend.accounts.tier_account_settings import parse_table, tier_mark, tiers_holding
from backend.page_url.page_url import path_in_origin
from backend.routes import tier_tabs as routes
from backend.terminal.page_template import pages_root_from
from backend.terminal.tier import containers_below, parent_tier, tier_path
from backend.tier_tabs import record, tier_tabs
from backend.tier_tabs.envelope import tab_name

#: The tiers of the sample, by the names of their folders, in the order they are listed
NAMES = [("A",), ("A", "S"), ("A", "S", "T"), ("B",), ("B", "ignored"), ("見本",)]
FORMS = {"old": ("projects", "subprojects"), "new": ("tiers", "tiers")}


def tier(form: str, names: tuple[str, ...]) -> str:
    outermost, below = FORMS[form]
    return "/".join([outermost, names[0], *(part for name in names[1:] for part in (below, name))])


def make_agent(folder: Path, form: str) -> Path:
    """An agent folder with the sample's tiers in one form, one of them kept out of git, and folders that are no tiers."""
    for names in NAMES:
        (folder / tier(form, names)).mkdir(parents=True, exist_ok=True)
    (folder / ".gitignore").write_text(f"/{tier(form, ('B', 'ignored'))}/\n", encoding="utf-8")
    for names in (("_archive",), (".hidden",), ("A", "_draft")):
        (folder / tier(form, names)).mkdir(parents=True)
    return folder


@pytest.fixture(params=["old", "new"])
def form(request) -> str:
    return request.param


@pytest.fixture
def agent(tmp_path, form) -> Path:
    return make_agent(tmp_path / "agents" / "main", form)


@pytest.fixture
def configured(monkeypatch, tmp_path, isolated_state, agent) -> None:
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"uploads_tmp": str(tmp_path / "uploads"), "agents": {
        "agent_a": {"cwd": str(agent), "display_name": "MAIN", "launch_alias": "main", "launcher": True,
                    "tier_tabs": True}}}))
    monkeypatch.setattr(config_mod, "CONFIG_PATH", path)
    config_mod.get_config.cache_clear()
    monkeypatch.setattr(record, "TIER_TABS_PATH", tmp_path / "data" / "tier_tabs.json")


def test_the_folders_give_the_same_tiers_in_either_form(agent, form):
    assert tier_tabs.folder_tiers(agent) == ["normal", *(tier(form, names) for names in NAMES)]


def test_the_tier_above_and_the_tiers_holding_one_are_the_same_in_either_form(form):
    deepest = tier(form, ("A", "S", "T"))
    middle, top = tier(form, ("A", "S")), tier(form, ("A",))
    assert [parent_tier(deepest), parent_tier(middle), parent_tier(top), parent_tier("normal")] == [
        middle, top, "normal", None]
    assert tiers_holding(deepest) == [deepest, middle, top]


@pytest.mark.parametrize("names, name", [(("A",), "A"), (("A", "S"), "A・S"), (("A", "S", "T"), "A・S・T"),
                                         (("見本",), "見本")])
def test_a_tab_has_the_same_name_in_either_form(form, names, name):
    assert tab_name(tier(form, names), "MAIN") == name


def test_each_tier_gets_one_tab(configured, isolated_state):
    placed = tier_tabs.place_new_tiers()
    assert [isolated_state.sessions_meta[sid].title for sid in placed] == [
        "MAIN", "A", "A・S", "A・S・T", "B", "B・ignored", "見本"]
    assert tier_tabs.place_new_tiers() == []


def test_a_tab_placed_below_takes_the_account_of_the_tier_above(configured, isolated_state, form):
    register_session("agent_a", "A", tier_tab=tier(form, ("A",)), account_id="work")
    assert tier_tabs.place_tab("agent_a", tier(form, ("A", "S", "T"))).account_id == "work"
    assert tier_tabs.place_tab("agent_a", tier(form, ("B",))).account_id is None


def test_a_row_of_accounts_covers_the_tiers_below_it_in_either_form(form):
    row = {"label": "A", "parent": "personal", "child": "personal"}
    table = parse_table({"tier_accounts": {"tiers": {tier_mark(tier(form, ("A",))): row}}}, None)
    assert table.for_tier(tier(form, ("A", "S", "T"))).label == "A"
    assert table.for_tier(tier(form, ("B",))).label is None


def test_tabs_open_places_a_tier_of_either_form_and_refuses_what_is_no_tier(configured, isolated_state, agent, form):
    door = FastAPI()
    door.include_router(routes.router)
    client = TestClient(door, client=("127.0.0.1", 50000))
    opened = client.post("/tier-tabs", data={"agent_dir": str(agent), "tier": tier(form, ("A", "S"))})
    assert (opened.status_code, opened.json()["title"]) == (200, "A・S")
    for mixed in ("projects/A/tiers/S", "tiers/A/subprojects/S", "tiers", "tiers/_archive"):
        (agent / mixed).mkdir(parents=True, exist_ok=True)
        refused = client.post("/tier-tabs", data={"agent_dir": str(agent), "tier": mixed})
        assert (refused.status_code, refused.json()["detail"]["code"]) == (400, "tier_tab_unknown_tier")


def test_a_path_that_mixes_the_forms_holds_no_tiers(tmp_path):
    for rel in ("projects/A/tiers/X", "tiers/A/subprojects/Y", "tiers/A/projects/Z", "projects/A/projects/W"):
        (tmp_path / rel).mkdir(parents=True)
    assert tier_tabs.folder_tiers(tmp_path) == ["normal", "tiers/A", "projects/A"]
    assert containers_below("projects/A/tiers/X") == () == containers_below("tiers/A/subprojects/Y")
    assert containers_below("normal") == ("tiers", "projects")


def test_a_link_left_at_the_old_name_does_not_hide_the_tiers_of_the_new_one(tmp_path):
    (tmp_path / "tiers/A/tiers/S").mkdir(parents=True)
    (tmp_path / "projects").symlink_to(tmp_path / "tiers")
    assert tier_tabs.folder_tiers(tmp_path) == ["normal", "tiers/A", "tiers/A/tiers/S"]


def test_a_page_of_a_tier_has_the_same_way_up_and_a_url_by_its_folder(agent, form):
    below = tier(form, ("A", "S"))
    page = tier_path(agent, below) / "pages/ses_x/index.html"
    assert pages_root_from(agent, page.parent) == "../../../../../../pages"
    served = ("*/pages", "*/projects/**/pages", "*/tiers/**/pages")
    assert path_in_origin(page, agent.parent, folders=served) == f"main/{below}/pages/ses_x/index.html"
