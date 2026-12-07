"""The operator's pins in the conversation list: a tab is pinned to the top of a folder, moved one place up or down,
or taken off, in at most one folder at a time, and the pins are kept in a file of the state folder that a restart reads
back (`_common/list_pins.py`, `_common/list_pin_moves.py`)."""
from __future__ import annotations

import json

import pytest

from backend._common import list_pins
from backend._common.list_pin_moves import MOVE_DOWN, MOVE_UP, PIN, UNPIN, NotPinned, with_action

ALIVE = {"a", "b", "c", "d"}


def _pinned(*steps: tuple[str, str, str]) -> dict:
    pins: dict = {}
    for action, folder, sid in steps:
        pins = with_action(pins, action, folder, sid, ALIVE)
    return pins


def test_a_tab_pinned_later_goes_above_the_ones_pinned_before():
    assert _pinned((PIN, "f", "a"), (PIN, "f", "b"), (PIN, "f", "c")) == {"f": ["c", "b", "a"]}


def test_a_tab_is_pinned_in_one_folder_only_so_pinning_it_in_another_takes_it_off_the_first():
    assert _pinned((PIN, "f", "a"), (PIN, "f", "b"), (PIN, "g", "a")) == {"f": ["b"], "g": ["a"]}


def test_up_and_down_move_a_pin_one_place_and_stay_at_the_ends():
    pins = _pinned((PIN, "f", "c"), (PIN, "f", "b"), (PIN, "f", "a"))              # a b c
    assert with_action(pins, MOVE_DOWN, "f", "a", ALIVE) == {"f": ["b", "a", "c"]}
    assert with_action(pins, MOVE_UP, "f", "c", ALIVE) == {"f": ["a", "c", "b"]}
    assert with_action(pins, MOVE_UP, "f", "a", ALIVE) == pins
    assert with_action(pins, MOVE_DOWN, "f", "c", ALIVE) == pins


def test_unpin_takes_a_tab_off_and_a_folder_left_with_none_goes():
    assert _pinned((PIN, "f", "a"), (PIN, "f", "b"), (UNPIN, "f", "a")) == {"f": ["b"]}
    assert _pinned((PIN, "f", "a"), (UNPIN, "f", "a")) == {}


@pytest.mark.parametrize("action", [MOVE_UP, MOVE_DOWN, UNPIN])
def test_a_move_of_a_tab_that_is_not_pinned_in_that_folder_is_refused(action):
    pins = _pinned((PIN, "f", "a"))
    with pytest.raises(NotPinned):
        with_action(pins, action, "g", "a", ALIVE)
    with pytest.raises(NotPinned):
        with_action(pins, action, "f", "b", ALIVE)


def test_a_closed_tab_is_dropped_so_a_move_never_stops_at_its_place():
    pins = {"f": ["a", "gone", "b"]}
    assert with_action(pins, MOVE_DOWN, "f", "a", ALIVE) == {"f": ["b", "a"]}


def test_the_pins_are_read_back_after_a_restart_with_each_tab_s_place(isolated_state):
    for sid in ("a", "b", "c"):
        isolated_state.sessions_meta[sid] = isolated_state.SessionDef(id=sid, agent_id="agent_a", title=sid, created_at=0)
    for sid in ("a", "b"):
        list_pins.change(PIN, "agent_a/Platform", sid)
    list_pins.change(PIN, "~other:agent_a", "c")
    assert list_pins.fields_of("b") == {"pin": 0, "pin_folder": "agent_a/Platform"}
    assert list_pins.fields_of("c") == {"pin": 0, "pin_folder": "~other:agent_a"}
    assert list_pins.fields_of("zzz") == {"pin": None, "pin_folder": None}

    assert json.loads(list_pins.LIST_PINS_PATH.read_text()) == {"agent_a/Platform": ["b", "a"], "~other:agent_a": ["c"]}
    assert list_pins.load() == {"agent_a/Platform": ["b", "a"], "~other:agent_a": ["c"]}


def test_a_missing_file_is_no_pins(tmp_path, monkeypatch):
    monkeypatch.setattr(list_pins, "LIST_PINS_PATH", tmp_path / "none.json")
    assert list_pins.load() == {}


@pytest.mark.parametrize(("text", "read"), [
    ("{not json", {}),
    ("[1, 2]", {}),
    ('{"f": "a", "g": ["x", 3]}', {"g": ["x"]}),
])
def test_a_broken_file_reads_as_far_as_it_holds_pins_and_never_stops_the_list(tmp_path, monkeypatch, text, read):
    broken = tmp_path / "broken.json"
    broken.write_text(text)
    monkeypatch.setattr(list_pins, "LIST_PINS_PATH", broken)
    assert list_pins.load() == read
