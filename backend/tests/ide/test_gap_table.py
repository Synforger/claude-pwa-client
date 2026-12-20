"""The least time between two hands of one kind to one window (`ide/gap_table.py`) and its use by `tell_window.py`:
the second `notify` within two seconds is dropped and counted, and one after them goes."""
from __future__ import annotations

import asyncio
import logging
from types import SimpleNamespace

import pytest

from backend.ide import gap_table, window_table
from backend.ide.hands import HANDS
from backend.ide.tell_window import tell
from backend.ide.window_table import Place


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(gap_table, "time", SimpleNamespace(monotonic=lambda: now[0]))
    monkeypatch.setattr(gap_table, "_last", {})
    monkeypatch.setattr(window_table, "_rows", {})
    monkeypatch.setattr(window_table, "_window_of_tab", {})
    return now


def _window(name: str = "win-1", tab: str = "ses_x") -> asyncio.Queue:
    async def make() -> asyncio.Queue:
        actions = window_table.connect(name)
        window_table.save_place(name, Place("app", "/work", None, None, None, 2))
        window_table.speak(tab, name)
        assert actions.get_nowait() == window_table.TALKER_CHANGED
        return actions

    return asyncio.run(make())


def _notify(tab: str = "ses_x", text: str = "done") -> None:
    tell(tab, HANDS["notify"], HANDS["notify"].check({"text": text}))


def test_a_notify_within_two_seconds_of_the_one_before_is_dropped_and_counted_and_the_next_after_them_goes(
        clock, caplog):
    actions = _window()
    _notify(text="first")
    clock[0] += 1.9
    _notify(text="second")
    clock[0] += 0.05
    _notify(text="third")
    assert gap_table.dropped_count("win-1", "notify") == 2
    assert actions.get_nowait() == {"kind": "notify", "args": {"text": "first", "level": "info"}}
    assert actions.empty()

    clock[0] += 0.1
    with caplog.at_level(logging.INFO, logger=gap_table.__name__):
        _notify(text="fourth")

    assert actions.get_nowait()["args"]["text"] == "fourth"
    assert gap_table.dropped_count("win-1", "notify") == 0
    assert "2 notify hand(s) to window win-1 were dropped" in caplog.text


def test_the_gap_is_kept_for_each_window_and_only_for_the_hands_whose_row_asks_for_it():
    first, second = _window("win-1", "ses_x"), _window("win-2", "ses_y")
    _notify("ses_x")
    _notify("ses_y")
    tell("ses_x", HANDS["decorate"], {"files": []})
    tell("ses_x", HANDS["decorate"], {"files": []})
    assert [first.qsize(), second.qsize()] == [3, 1]
    assert gap_table.dropped_count("win-1", "notify") == 0


def test_a_window_of_the_first_protocol_is_refused_before_the_gap_is_looked_at():
    _window()
    window_table.save_place("win-1", Place("app", "/work", None, None, None, None))
    with pytest.raises(window_table.ExtensionOld):
        _notify()
    assert gap_table.dropped_count("win-1", "notify") == 0


def test_a_row_that_was_not_touched_for_long_is_forgotten(clock):
    _window()
    _notify()
    clock[0] += gap_table.FORGET_AFTER_SEC + 1
    assert gap_table.allow("win-9", "notify", 2.0)
    assert ("win-1", "notify") not in gap_table._last
