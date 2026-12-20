"""Moving a tab into the list's folder "Other" or back above it: the choice is made where the tab's name and
notifications are changed, is kept with the tab's definition, and the list that is on screen hears of it
(`routes/sessions.py`, `_common/state.py`, `routes/overview.py`)."""
from __future__ import annotations

import json

import pytest
from fastapi import HTTPException

from backend._common import state as state_mod


@pytest.fixture
def sessions_mod():
    """The sessions route, imported when a test runs: it reads the agents of the configuration when it is first imported,
    and the suite's configuration is put in place only once a test has started."""
    import backend.routes.sessions as module  # noqa: PLC0415
    return module


@pytest.fixture
def tab(isolated_state):
    return isolated_state.register_session("agent_a", title="T")


def test_a_new_tab_has_no_choice_so_the_screen_decides(tab, sessions_mod):
    assert tab.list_in_other is None and sessions_mod.session_row(tab)["list_in_other"] is None


def test_the_choice_is_made_both_ways_through_the_door_of_the_name_and_leaves_the_rest(tab, sessions_mod):
    row = sessions_mod.patch_session(tab.id, {"list_in_other": True})
    assert (row["list_in_other"], tab.list_in_other, tab.title) == (True, True, "T")
    row = sessions_mod.patch_session(tab.id, {"list_in_other": False})
    assert (row["list_in_other"], tab.list_in_other) == (False, False)
    sessions_mod.patch_session(tab.id, {"title": "Named"})
    assert tab.list_in_other is False                               # a change of another field leaves the choice


@pytest.mark.parametrize("value", ["yes", 1, 0, []])
def test_a_value_that_is_not_true_or_false_is_refused_and_nothing_changes(tab, sessions_mod, value):
    with pytest.raises(HTTPException) as refused:
        sessions_mod.patch_session(tab.id, {"list_in_other": value})
    assert refused.value.status_code == 400 and tab.list_in_other is None


@pytest.mark.parametrize("choice", [True, False, None])
def test_the_choice_is_kept_across_a_restart_of_the_backend(tab, sessions_mod, choice):
    if choice is not None:
        sessions_mod.patch_session(tab.id, {"list_in_other": choice})
    state_mod.save_sessions_meta()
    assert json.loads(state_mod.SESSION_META_PATH.read_text())[0]["list_in_other"] is choice
    state_mod.sessions_meta.clear()
    state_mod.sessions_meta.update(state_mod._load_sessions_meta())
    assert state_mod.sessions_meta[tab.id].list_in_other is choice


def test_the_overview_carries_the_choice_to_a_list_that_is_already_on_screen(tab, sessions_mod):
    from backend.routes.overview import _build_sessions_overview  # noqa: PLC0415
    sessions_mod.patch_session(tab.id, {"list_in_other": True})
    assert _build_sessions_overview()[tab.id]["list_in_other"] is True
