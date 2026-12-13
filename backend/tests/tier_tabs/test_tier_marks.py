"""The mark of a tier's tab (`SessionDef.tier_tab`) on a tab the operator opened with +, and the forks of a closed tab.

A tab the backend places carries the mark from the start; a tab the operator opens and works in a tier gets it at the
next look of the tier tabs (`settle_records`), which also puts a fork whose parent is gone at the top. A closed tab
hands its forks to its own parent, and its mark to the oldest fork in the same tier. Nothing here starts a process: the
stop of a tab is replaced, and the records are the test's own.
"""

from __future__ import annotations

import asyncio
import json
import logging

import pytest

import backend._common.config as config_mod
from backend._common.state import SessionDef
from backend.routes import sessions as sessions_routes
from backend.terminal import tab_tier
from backend.tier_tabs import tier_tabs

TIER = "tiers/A"
BELOW = "tiers/A/tiers/S"


@pytest.fixture
def configured(monkeypatch, tmp_path, isolated_state) -> None:
    """MAIN works in tiers (A, A/S, B); PLAIN has no launcher, so its tabs work in no tier."""
    folder = tmp_path / "agents" / "main"
    for tier in (TIER, BELOW, "tiers/B"):
        (folder / tier).mkdir(parents=True)
    agents = {
        "agent_a": {"cwd": str(folder), "display_name": "MAIN", "launch_alias": "main", "launcher": True},
        "agent_plain": {"cwd": str(folder), "display_name": "PLAIN"},
    }
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"uploads_tmp": str(tmp_path / "uploads"), "agents": agents}))
    monkeypatch.setattr(config_mod, "CONFIG_PATH", path)
    config_mod.get_config.cache_clear()
    monkeypatch.setattr(isolated_state, "sessions_overview", type("O", (), {"notify": staticmethod(lambda: None)})())


def started(session_id: str, tier: str) -> None:
    """The tab's claude was found working in `tier`, then the tier tabs looked."""
    tab_tier.set_tier(session_id, tier)
    tier_tabs.settle_records()


def tab(state, session_id: str, *, agent_id: str = "agent_a", created_at: int = 0, **fields) -> SessionDef:
    meta = SessionDef(id=session_id, agent_id=agent_id, title=session_id, created_at=created_at, **fields)
    state.sessions_meta[session_id] = meta
    return meta


# --- a tab started in a tier is marked -----------------------------------------------------------------------

def test_a_tab_the_operator_started_in_a_tier_is_that_tier_s_tab(configured, isolated_state, caplog):
    tab(isolated_state, "ses_mine")
    with caplog.at_level(logging.INFO):
        started("ses_mine", BELOW)
    assert isolated_state.sessions_meta["ses_mine"].tier_tab == BELOW
    assert "tier tab marked session=ses_mine tier=tiers/A/tiers/S" in caplog.text


def test_the_mark_is_saved_with_the_tier(configured, isolated_state):
    tab(isolated_state, "ses_mine")
    started("ses_mine", TIER)
    saved = {row["id"]: row for row in json.loads(isolated_state.SESSION_META_PATH.read_text())}
    assert saved["ses_mine"]["tier_tab"] == TIER and saved["ses_mine"]["tier"] == TIER


@pytest.mark.parametrize(("name", "fields", "tier"), [
    ("a child tab", {"child": True, "parent_id": "ses_boss"}, TIER),
    ("a fork", {"parent_id": "ses_boss"}, TIER),
    ("the agent's own folder", {}, "normal"),
    ("a tier the agent has no folder for", {}, "tiers/Z"),
    ("a tab marked for another tier", {"tier_tab": "tiers/B"}, TIER),
    ("an agent that works in no tier", {"agent_id": "agent_plain"}, TIER),
])
def test_a_tab_that_is_not_the_one_is_not_marked(configured, isolated_state, name, fields, tier):
    tab(isolated_state, "ses_boss", tier="normal")    # the parent of the child tab and of the fork is still a tab
    tab(isolated_state, "ses_x", **fields)
    started("ses_x", tier)
    marked = isolated_state.sessions_meta["ses_x"].tier_tab
    assert marked == fields.get("tier_tab"), name


def test_a_tier_with_a_main_tab_marks_no_second(configured, isolated_state):
    tab(isolated_state, "ses_placed", tier_tab=TIER)
    tab(isolated_state, "ses_second")
    started("ses_second", TIER)
    assert isolated_state.sessions_meta["ses_second"].tier_tab is None


def test_a_child_tab_marked_for_the_tier_does_not_count_as_its_main(configured, isolated_state):
    tab(isolated_state, "ses_kid", child=True, parent_id="ses_boss", tier_tab=TIER)
    tab(isolated_state, "ses_mine")
    started("ses_mine", TIER)
    assert isolated_state.sessions_meta["ses_mine"].tier_tab == TIER


def test_the_main_tab_of_another_agent_does_not_count(configured, isolated_state):
    tab(isolated_state, "ses_other", agent_id="agent_plain", tier_tab=TIER)
    tab(isolated_state, "ses_mine")
    started("ses_mine", TIER)
    assert isolated_state.sessions_meta["ses_mine"].tier_tab == TIER


# --- the forks of a closed tab ---------------------------------------------------------------------------------

def forked_tabs(state) -> None:
    """`ses_x` (the tier's tab, a fork of `ses_top`) with two forks and a child tab; the newer fork works elsewhere."""
    tab(state, "ses_top", created_at=1)
    tab(state, "ses_x", created_at=2, parent_id="ses_top", tier_tab=TIER, tier=TIER)
    tab(state, "ses_new", created_at=30, parent_id="ses_x", tier=TIER)
    tab(state, "ses_old", created_at=10, parent_id="ses_x", tier=TIER)
    tab(state, "ses_kid", created_at=20, parent_id="ses_x", child=True)


def test_the_forks_of_a_closed_tab_go_to_its_parent_and_the_oldest_takes_the_mark(configured, isolated_state, caplog):
    forked_tabs(isolated_state)
    with caplog.at_level(logging.INFO):
        assert isolated_state.release_forks_of("ses_x") == 2
    metas = isolated_state.sessions_meta
    assert (metas["ses_old"].parent_id, metas["ses_old"].tier_tab) == ("ses_top", TIER)
    assert (metas["ses_new"].parent_id, metas["ses_new"].tier_tab) == ("ses_top", None)
    assert (metas["ses_kid"].parent_id, metas["ses_kid"].tier_tab) == ("ses_x", None)
    assert "fork reparented session=ses_old parent=ses_top tier_tab=tiers/A" in caplog.text
    assert "fork reparented session=ses_new parent=ses_top tier_tab=none" in caplog.text


def test_the_forks_of_a_tab_at_the_top_go_to_the_top(configured, isolated_state):
    forked_tabs(isolated_state)
    isolated_state.sessions_meta["ses_x"].parent_id = None
    isolated_state.release_forks_of("ses_x")
    assert isolated_state.sessions_meta["ses_old"].parent_id is None


def test_the_mark_stays_unmoved_when_no_fork_works_in_the_same_tier(configured, isolated_state):
    forked_tabs(isolated_state)
    isolated_state.sessions_meta["ses_old"].tier = "tiers/B"
    isolated_state.sessions_meta["ses_new"].tier = None
    isolated_state.release_forks_of("ses_x")
    assert [m.tier_tab for m in isolated_state.sessions_meta.values() if m.id in ("ses_old", "ses_new")] == [None, None]
    assert isolated_state.sessions_meta["ses_old"].parent_id == "ses_top"


def test_a_tab_without_a_mark_hands_over_no_mark(configured, isolated_state):
    forked_tabs(isolated_state)
    isolated_state.sessions_meta["ses_x"].tier_tab = None
    isolated_state.release_forks_of("ses_x")
    assert isolated_state.sessions_meta["ses_old"].tier_tab is None


def test_closing_a_tab_hands_over_its_forks(configured, isolated_state, monkeypatch):
    async def stopped(_: str) -> bool:
        return True

    monkeypatch.setattr(sessions_routes, "stop_tab", stopped)
    monkeypatch.setattr(sessions_routes, "clear_child_folder", lambda _: None)
    forked_tabs(isolated_state)
    asyncio.run(sessions_routes._close_tab("ses_x"))
    metas = isolated_state.sessions_meta
    assert "ses_x" not in metas
    assert (metas["ses_old"].parent_id, metas["ses_old"].tier_tab) == ("ses_top", TIER)
    assert metas["ses_kid"].parent_id == "ses_x"


# --- the records the backend already holds ---------------------------------------------------------------------

def test_settling_moves_the_forks_of_a_gone_tab_and_marks_a_tier_without_a_main(configured, isolated_state, caplog):
    tab(isolated_state, "ses_fork", created_at=5, parent_id="ses_gone", tier=TIER)
    tab(isolated_state, "ses_later", created_at=9, tier=TIER)
    tab(isolated_state, "ses_kid", created_at=1, child=True, parent_id="ses_gone", tier=TIER)
    with caplog.at_level(logging.INFO):
        assert tier_tabs.settle_records() == (1, 1)
    metas = isolated_state.sessions_meta
    assert (metas["ses_fork"].parent_id, metas["ses_fork"].tier_tab) == (None, TIER)
    assert metas["ses_later"].tier_tab is None
    assert (metas["ses_kid"].parent_id, metas["ses_kid"].tier_tab) == ("ses_gone", None)
    assert "tier tab records settled marked=1 reparented=1" in caplog.text


def test_settling_marks_the_oldest_tab_that_may_carry_it(configured, isolated_state):
    tab(isolated_state, "ses_kid", created_at=1, child=True, parent_id="ses_boss", tier=BELOW)
    tab(isolated_state, "ses_fork", created_at=2, parent_id="ses_boss", tier=BELOW)
    tab(isolated_state, "ses_b", created_at=3, tier=BELOW)
    tab(isolated_state, "ses_a", created_at=4, tier=BELOW)
    tab(isolated_state, "ses_boss", created_at=0, tier="normal")
    tab(isolated_state, "ses_plain", agent_id="agent_plain", created_at=0, tier="tiers/B")
    assert tier_tabs.settle_records() == (1, 0)
    marks = {m.id: m.tier_tab for m in isolated_state.sessions_meta.values()}
    assert marks == {"ses_kid": None, "ses_fork": None, "ses_b": BELOW, "ses_a": None, "ses_boss": None,
                     "ses_plain": None}


def test_settling_leaves_a_tier_that_has_a_main_alone_and_writes_nothing_twice(configured, isolated_state):
    tab(isolated_state, "ses_main", created_at=9, tier_tab=TIER, tier=TIER)
    tab(isolated_state, "ses_older", created_at=1, tier=TIER)
    tab(isolated_state, "ses_b", created_at=2, tier="tiers/B")
    assert tier_tabs.settle_records() == (1, 0)
    first = isolated_state.SESSION_META_PATH.read_text()
    assert tier_tabs.settle_records() == (0, 0)
    assert isolated_state.SESSION_META_PATH.read_text() == first
    assert isolated_state.sessions_meta["ses_older"].tier_tab is None
    assert isolated_state.sessions_meta["ses_b"].tier_tab == "tiers/B"


def test_each_look_settles_before_it_places(configured, monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(tier_tabs, "settle_records", lambda: calls.append("settle") or (0, 0))
    monkeypatch.setattr(tier_tabs, "place_new_tiers", lambda: calls.append("place") or [])
    monkeypatch.setattr(tier_tabs, "rename_earlier_names", lambda: calls.append("rename") or [])

    async def two_looks() -> None:
        task = asyncio.create_task(tier_tabs.tier_tabs_loop(interval_sec=0.01, first_delay_sec=0.01))
        await asyncio.sleep(0.1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(two_looks())
    assert calls[:6] == ["settle", "place", "rename"] * 2

