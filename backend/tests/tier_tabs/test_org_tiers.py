"""The tiers of an agent whose folder has organisations (`orgs/<O>`) beside projects at its root, read in the one
grammar of `terminal/tier.py`: which tiers the tier tabs list, the tier above each, the names of their tabs, and the
tailnet URL of a page in each tier's `pages` folder (= `tabs page-url`)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import backend._common.config as config_mod
from backend.terminal.tier import containers_below, parent_tier, tier_steps
from backend.tier_tabs import record, tier_tabs
from backend.tier_tabs.envelope import tab_name

PAGE_PORT = 8799
SERVED = {"TCP": {str(PAGE_PORT): {"HTTPS": True}},
          "Web": {f"mac.tailnet.ts.net:{PAGE_PORT}": {"Handlers": {"/": {"Proxy": f"http://127.0.0.1:{PAGE_PORT}"}}}}}
#: The folders the page origin serves: the lines for projects at the root and the one line that adds organisations
PAGE_FOLDERS = ("*/pages", "*/projects/**/pages", "*/orgs/**/pages")

#: The sample tree: two organisations (one with a project, its subproject, one below that and a subproject git
#: ignores; the other with nothing below it), a project at the root with one subproject, and folders that are not tiers
TIER_FOLDERS = (
    "orgs/org-a/projects/proj/subprojects/sub/subprojects/deep",
    "orgs/org-a/projects/proj/subprojects/ignored",
    "orgs/org-a/projects/_template-project",
    "orgs/org-a/.claude/skills",
    "orgs/org-b",
    "orgs/_template-org",
    "projects/solo/subprojects/part",
)
#: Each tier in the order the tier tabs list them, with the name of its tab and the tier above it
TIERS = (
    ("normal", "MAIN", None),
    ("orgs/org-a", "org-a", "normal"),
    ("orgs/org-a/projects/proj", "org-a・proj", "orgs/org-a"),
    ("orgs/org-a/projects/proj/subprojects/ignored", "org-a・ignored", "orgs/org-a/projects/proj"),
    ("orgs/org-a/projects/proj/subprojects/sub", "org-a・sub", "orgs/org-a/projects/proj"),
    ("orgs/org-a/projects/proj/subprojects/sub/subprojects/deep", "org-a・deep",
     "orgs/org-a/projects/proj/subprojects/sub"),
    ("orgs/org-b", "org-b", "normal"),
    ("projects/solo", "solo", "normal"),
    ("projects/solo/subprojects/part", "solo・part", "projects/solo"),
)


def make_sample_tree(folder: Path) -> Path:
    """The sample tree in `folder`, with a `pages/index.html` in the agent's folder and in every tier."""
    for rel in TIER_FOLDERS:
        (folder / rel).mkdir(parents=True)
    (folder / ".gitignore").write_text("orgs/org-a/projects/proj/subprojects/ignored/\n", encoding="utf-8")
    for tier, _, _ in TIERS:
        pages = folder / ("" if tier == "normal" else tier) / "pages"
        pages.mkdir(parents=True, exist_ok=True)
        (pages / "index.html").write_text("<p>page</p>", encoding="utf-8")
    return folder


@pytest.fixture
def agent(tmp_path) -> Path:
    return make_sample_tree(tmp_path / "agents" / "main")


@pytest.fixture
def configured(monkeypatch, tmp_path, isolated_state, agent) -> None:
    path = tmp_path / "config.json"
    agents = {"agent_a": {"cwd": str(agent), "display_name": "MAIN", "launch_alias": "main", "launcher": True,
                          "tier_tabs": True}}
    path.write_text(json.dumps({"uploads_tmp": str(tmp_path / "uploads"), "agents": agents}))
    monkeypatch.setattr(config_mod, "CONFIG_PATH", path)
    config_mod.get_config.cache_clear()
    monkeypatch.setattr(record, "TIER_TABS_PATH", tmp_path / "data" / "tier_tabs.json")


# --- the tiers, the tier above and the names -----------------------------------------------------------------

def test_the_tiers_are_the_organisations_their_projects_and_the_projects_at_the_root(agent):
    assert tier_tabs.folder_tiers(agent) == [tier for tier, _, _ in TIERS]


@pytest.mark.parametrize("tier, _name, above", TIERS)
def test_the_tier_above_is_one_pair_of_folders_up(tier, _name, above):
    assert parent_tier(tier) == above


@pytest.mark.parametrize("tier, name, _above", TIERS)
def test_a_tab_is_named_after_its_organisation_or_root_project_and_its_own_folder(tier, name, _above):
    assert tab_name(tier, "MAIN") == name


def test_every_tier_gets_one_tab_named_after_it(configured, isolated_state):
    placed = tier_tabs.place_new_tiers()
    metas = [isolated_state.sessions_meta[sid] for sid in placed]
    assert [(m.tier_tab, m.title) for m in metas] == [(tier, name) for tier, name, _ in TIERS]


def test_a_tab_of_an_organisation_s_project_works_under_the_organisation_s_account(configured, isolated_state):
    from backend._common.state import register_session  # noqa: PLC0415
    register_session("agent_a", "org-a", tier_tab="orgs/org-a", account_id="work")
    assert tier_tabs.place_tab("agent_a", "orgs/org-a/projects/proj/subprojects/sub").account_id == "work"
    assert tier_tabs.place_tab("agent_a", "orgs/org-b").account_id is None


@pytest.mark.parametrize("value", [
    "orgs", "orgs/org-a/subprojects/sub", "orgs/org-a/orgs/org-b", "projects/solo/projects/p", "subprojects/s",
    "projects/solo/research", "orgs/org-a/projects/proj/research/x", "projects//solo", "projects/solo/orgs/org-a",
])
def test_a_value_outside_the_grammar_is_no_tier(value):
    assert tier_steps(value) is None
    assert containers_below(value) == ()


def test_the_tiers_below_follow_the_grammar():
    assert containers_below("normal") == ("orgs", "projects")
    assert containers_below("orgs/org-a") == ("projects",)
    assert containers_below("orgs/org-a/projects/proj") == ("subprojects",)
    assert containers_below("projects/solo/subprojects/part") == ("subprojects",)


# --- tabs open <tier> -----------------------------------------------------------------------------------------

def test_a_closed_tab_of_an_organisation_s_tier_is_placed_again_on_request(configured, isolated_state, agent):
    from starlette.testclient import TestClient  # noqa: PLC0415
    from fastapi import FastAPI  # noqa: PLC0415
    from backend.routes import tier_tabs as routes  # noqa: PLC0415
    app = FastAPI()
    app.include_router(routes.router)
    with TestClient(app) as c:
        placed = c.post("/tier-tabs", data={"agent_dir": str(agent), "tier": "orgs/org-a/projects/proj"})
        refused = c.post("/tier-tabs", data={"agent_dir": str(agent), "tier": "orgs/org-a/projects/_template-project"})
    assert placed.status_code == 200 and placed.json()["title"] == "org-a・proj"
    assert refused.status_code == 400 and refused.json()["detail"]["code"] == "tier_tab_unknown_tier"


# --- tabs page-url ---------------------------------------------------------------------------------------------

@pytest.fixture
def page_origin(tmp_path, monkeypatch, agent):
    """The page origin is the folder of the agents, serving `PAGE_FOLDERS` on the tailnet."""
    import backend.routes.files as files_mod  # noqa: PLC0415
    import backend.routes.page_url as page_url_routes  # noqa: PLC0415
    folder = agent.parent.resolve()
    monkeypatch.setattr(page_url_routes, "page_origin", lambda: (folder, PAGE_PORT))
    monkeypatch.setattr(page_url_routes, "page_folders", lambda: PAGE_FOLDERS, raising=False)
    monkeypatch.setattr(files_mod, "page_listening", True)
    monkeypatch.setattr(page_url_routes, "serve_status", lambda: SERVED)
    return folder


def asked(path: Path):
    from fastapi.testclient import TestClient  # noqa: PLC0415
    from backend.main import app  # noqa: PLC0415
    return TestClient(app).get("/page-url", params={"path": str(path)})


@pytest.mark.parametrize("tier", [tier for tier, _, _ in TIERS])
def test_a_page_of_every_tier_gets_its_tailnet_url(page_origin, agent, tier):
    rel = "" if tier == "normal" else f"{tier}/"
    response = asked(agent / rel / "pages/index.html")
    assert response.status_code == 200, response.text
    assert response.json() == {"url": f"https://mac.tailnet.ts.net:{PAGE_PORT}/main/{rel}pages/index.html"}


def test_a_page_of_a_template_folder_gets_no_url(page_origin, agent):
    template = agent / "orgs/_template-org/pages"
    template.mkdir(parents=True)
    (template / "index.html").write_text("x", encoding="utf-8")
    response = asked(template / "index.html")
    assert (response.status_code, response.json()["detail"]["code"]) == (400, "page_outside_origin")


def test_without_the_line_for_organisations_their_pages_get_no_url(page_origin, agent, monkeypatch):
    import backend.routes.page_url as page_url_routes  # noqa: PLC0415
    monkeypatch.setattr(page_url_routes, "page_folders", lambda: PAGE_FOLDERS[:2], raising=False)
    assert asked(agent / "projects/solo/subprojects/part/pages/index.html").status_code == 200
    assert asked(agent / "orgs/org-a/pages/index.html").status_code == 400
