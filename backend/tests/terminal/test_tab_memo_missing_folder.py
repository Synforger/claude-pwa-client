"""A tab whose tier is known but whose folder is not there gets no memo and no top page (`terminal/tab_memo.py`): nothing is
made in the agent's own folder instead. A tab whose tier is `normal`, or not known, is placed in the agent's folder as before."""
from __future__ import annotations

import logging

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

from backend.terminal.memo_migration import migrate_memos
from backend.terminal.page_template import template_file
from backend.terminal.runner import tmux_session_env_args
from backend.terminal.tab_memo import memo_folder, memo_path, page_path, tier_folder
from backend.terminal.tab_page import make_page, shown_page

MISSING_TIER = "tiers/renamed-away"


@pytest.fixture
def tab(a_tab):
    return a_tab


@pytest.fixture
def client(tab):
    # the memo routes hold the config as it is when they are loaded: load them after the test's config is in place
    import backend.routes.notes as notes  # noqa: PLC0415
    app = FastAPI()
    app.include_router(notes.router)
    return TestClient(app)


@pytest.fixture
def template(agent_folder):
    path = template_file(agent_folder)
    path.parent.mkdir(parents=True)
    path.write_text("<html>{{title}}</html>", encoding="utf-8")
    return path


def folders_below(agent_folder):
    """Every folder and file under the agent's folder, so that a test sees that nothing new appeared."""
    return sorted(path.relative_to(agent_folder).as_posix() for path in agent_folder.rglob("*"))


def test_a_known_tier_without_a_folder_has_no_place_for_a_memo_or_a_page(tab, agent_folder):
    tab.tier = MISSING_TIER
    assert (memo_folder(tab.id), memo_path(tab.id), page_path(tab.id)) == (None, None, None)
    assert tier_folder(tab.id) == agent_folder


@pytest.mark.parametrize("tier", ["normal", None])
def test_a_tab_of_the_normal_tier_or_of_none_is_placed_in_the_agent_s_folder(tab, agent_folder, tier):
    tab.tier = tier
    assert memo_path(tab.id) == agent_folder / "pages" / tab.id / "memo.md"
    assert page_path(tab.id) == agent_folder / "pages" / tab.id / "index.html"


def test_a_tier_with_a_folder_is_placed_in_it(tab, agent_folder):
    (agent_folder / MISSING_TIER).mkdir(parents=True)
    tab.tier = MISSING_TIER
    assert memo_path(tab.id) == agent_folder / MISSING_TIER / "pages" / tab.id / "memo.md"


def test_the_top_page_is_not_made_and_the_log_says_so(tab, agent_folder, template, caplog):
    tab.tier = MISSING_TIER
    before = folders_below(agent_folder)
    with caplog.at_level(logging.INFO, logger="backend.terminal.tab_memo"):
        assert make_page(tab.id) is None
    assert folders_below(agent_folder) == before
    assert shown_page(tab.id) is None
    [line] = [record for record in caplog.records if "top page not made" in record.getMessage()]
    assert (line.levelno, tab.id in line.getMessage()) == (logging.INFO, True)


def test_the_memo_reads_empty_and_a_write_is_refused_and_nothing_is_made(client, tab, agent_folder, caplog):
    tab.tier = MISSING_TIER
    before = folders_below(agent_folder)
    assert client.get(f"/sessions/{tab.id}/note").json() == {"path": None, "content": "", "page": None}
    with caplog.at_level(logging.INFO, logger="backend.terminal.tab_memo"):
        refused = client.put(f"/sessions/{tab.id}/note", json={"content": "メモ"})
    assert (refused.status_code, refused.json()["detail"]["code"]) == (409, "note_tier_folder_missing")
    assert any("memo not made" in record.getMessage() for record in caplog.records)
    assert folders_below(agent_folder) == before
    assert not (agent_folder / "pages").exists()


def test_a_memo_of_the_normal_tier_is_still_written(client, tab, agent_folder):
    tab.tier = "normal"
    assert client.put(f"/sessions/{tab.id}/note", json={"content": "メモ"}).status_code == 200
    assert (agent_folder / "pages" / tab.id / "memo.md").read_text(encoding="utf-8") == "メモ"


def test_the_tab_is_given_no_memo_path_to_write_to(tab, agent_folder):
    tab.tier = MISSING_TIER
    args = tmux_session_env_args(tab.id, None)
    assert not any(arg.startswith("PWA_NOTE=") for arg in args) and f"PWA_SID={tab.id}" in args
    tab.tier = "normal"
    assert f"PWA_NOTE={agent_folder / 'pages' / tab.id / 'memo.md'}" in tmux_session_env_args(tab.id, None)


def test_an_earlier_memo_of_such_a_tab_stays_where_it_is(tab, agent_folder, tmp_path):
    tab.tier = MISSING_TIER
    legacy = tmp_path / "legacy-notes"
    legacy.mkdir()
    (legacy / f"{tab.id}.md").write_text("x", encoding="utf-8")
    records = migrate_memos(legacy)
    assert records == [f"memo left in place (= its tier has no folder): {legacy / f'{tab.id}.md'}"]
    assert (legacy / f"{tab.id}.md").read_text(encoding="utf-8") == "x"
    assert not (agent_folder / "pages").exists()
