"""Taking the sleep mark off a tab whose claude runs again (`sleep/sleep_mark.py`): who may take it off, when it is left,
and that only the call that took it off saves, tells the screen and writes the log line. No tmux and no claude: the
pane's claude is a number the test gives, and the screen's notice and the save are counted."""
from __future__ import annotations

import asyncio
import json
import threading
import time
from pathlib import Path

import pytest

import backend.sleep.sleep_mark as sleep_mark
from backend._common.state import SleepMark, register_session
from backend.accounts.tab_claim import claimed
from backend.sleep import sleeper
from backend.terminal import input_ready

SLEPT_SID = "7a1c9e2e-1111-2222-3333-444455556666"
OTHER_SID = "0b0b0b0b-1111-2222-3333-444455556666"


class Mark:
    """A sleeping tab with the reads replaced: the claude in the pane, the record the tab is bound to, the notices to the
    screen and the saves."""

    def __init__(self, monkeypatch, isolated_state, *, pid: int | None = 4242, record: Path | None = None):
        self.meta = register_session("agent_a", title="T")
        self.meta.sleep = SleepMark(claude_sid=SLEPT_SID, record="/nonexistent/x.jsonl", slept_at=int(time.time()) - 3600)
        self.pane_looks, self.notices, self.saves = 0, 0, 0
        self.pid, self.record = pid, record
        monkeypatch.setattr(sleep_mark, "claude_pid_in_pane", self._pid_in_pane)
        monkeypatch.setattr(sleep_mark.jsonl_watcher, "get_jsonl_for", lambda _sid: self.record)
        monkeypatch.setattr(sleep_mark.sessions_overview, "notify", self._notify)
        monkeypatch.setattr(sleep_mark, "save_sessions_meta", self._save)

    def _pid_in_pane(self, _sid: str) -> int | None:
        self.pane_looks += 1
        return self.pid

    def _notify(self) -> None:
        self.notices += 1

    def _save(self) -> None:
        self.saves += 1

    def clear(self, **kwargs) -> bool:
        return asyncio.run(sleep_mark.clear_when_awake(self.meta, **kwargs))


def _woke_lines(caplog) -> list:
    return [record for record in caplog.records if record.getMessage().startswith("sleep: woke")]


def test_a_tab_whose_claude_runs_loses_its_mark_and_the_screen_is_told_once(monkeypatch, isolated_state, caplog):
    caplog.set_level("INFO", logger="backend.sleep.sleep_mark")
    tab = Mark(monkeypatch, isolated_state)

    assert tab.clear(bound_claude_sid=SLEPT_SID) is True

    assert tab.meta.sleep is None
    assert (tab.saves, tab.notices) == (1, 1)
    lines = _woke_lines(caplog)
    assert [(line.levelname, line.getMessage()) for line in lines] == [
        ("INFO", f"sleep: woke session={tab.meta.id} claude_sid={SLEPT_SID} bound={SLEPT_SID}")]


def test_a_tab_without_a_mark_is_not_looked_at_saved_or_told(monkeypatch, isolated_state, caplog):
    tab = Mark(monkeypatch, isolated_state)
    tab.meta.sleep = None

    assert tab.clear(bound_claude_sid=SLEPT_SID) is False

    assert (tab.pane_looks, tab.saves, tab.notices) == (0, 0, 0)
    assert _woke_lines(caplog) == []


def test_a_tab_with_no_claude_in_its_pane_keeps_its_mark(monkeypatch, isolated_state, caplog):
    tab = Mark(monkeypatch, isolated_state, pid=None)

    assert tab.clear(bound_claude_sid=SLEPT_SID) is False

    assert tab.meta.sleep is not None
    assert (tab.saves, tab.notices) == (0, 0) and _woke_lines(caplog) == []


def test_a_tab_another_feature_holds_keeps_its_mark_for_the_next_look(monkeypatch, isolated_state):
    tab = Mark(monkeypatch, isolated_state)
    with claimed(tab.meta.id) as mine:
        assert mine
        assert tab.clear(bound_claude_sid=SLEPT_SID) is False
    assert tab.meta.sleep is not None and tab.saves == 0
    assert tab.clear(bound_claude_sid=SLEPT_SID) is True


def test_a_tab_falling_asleep_keeps_its_mark(monkeypatch, isolated_state):
    tab = Mark(monkeypatch, isolated_state)
    monkeypatch.setattr(sleeper, "_falling_asleep", {tab.meta.id})

    assert tab.clear(bound_claude_sid=SLEPT_SID) is False

    assert tab.meta.sleep is not None and (tab.pane_looks, tab.saves, tab.notices) == (0, 0, 0)


def test_a_sleep_that_starts_while_the_pane_is_looked_at_keeps_its_mark(monkeypatch, isolated_state):
    tab = Mark(monkeypatch, isolated_state)

    def pane_while_the_sleep_starts(_sid):
        sleeper._falling_asleep.add(tab.meta.id)
        return 4242

    monkeypatch.setattr(sleep_mark, "claude_pid_in_pane", pane_while_the_sleep_starts)
    try:
        assert tab.clear(bound_claude_sid=SLEPT_SID) is False
    finally:
        sleeper._falling_asleep.discard(tab.meta.id)
    assert tab.meta.sleep is not None and (tab.saves, tab.notices) == (0, 0)


def test_the_look_that_waits_for_the_pane_while_the_hook_takes_the_mark_off_does_nothing_and_logs_nothing(
        monkeypatch, isolated_state, caplog):
    caplog.set_level("INFO", logger="backend.sleep.sleep_mark")
    tab = Mark(monkeypatch, isolated_state)
    patrol_is_in_the_pane, patrol_may_go_on = threading.Event(), threading.Event()
    looks: list[str] = []

    def pane(_sid):
        looks.append("patrol" if not looks else "hook")
        if looks[-1] == "patrol":
            patrol_is_in_the_pane.set()
            assert patrol_may_go_on.wait(5)
        return 4242

    monkeypatch.setattr(sleep_mark, "claude_pid_in_pane", pane)

    async def both() -> tuple[bool, bool]:
        patrol = asyncio.create_task(sleep_mark.clear_when_awake(tab.meta))
        await asyncio.to_thread(patrol_is_in_the_pane.wait, 5)
        hook = await sleep_mark.clear_when_awake(tab.meta, bound_claude_sid=SLEPT_SID)
        patrol_may_go_on.set()
        return await patrol, hook

    assert asyncio.run(both()) == (False, True)
    assert (tab.saves, tab.notices) == (1, 1)
    assert len(_woke_lines(caplog)) == 1


def test_the_hook_s_conversation_is_the_one_logged_and_a_record_that_is_not_there_yet_is_no_warning(
        monkeypatch, isolated_state, caplog):
    caplog.set_level("INFO", logger="backend.sleep.sleep_mark")
    tab = Mark(monkeypatch, isolated_state, record=None)

    assert tab.clear(bound_claude_sid=SLEPT_SID) is True

    assert [line.levelname for line in _woke_lines(caplog)] == ["INFO"]


def test_a_conversation_other_than_the_one_that_slept_is_a_warning(monkeypatch, isolated_state, caplog):
    caplog.set_level("INFO", logger="backend.sleep.sleep_mark")
    tab = Mark(monkeypatch, isolated_state)

    assert tab.clear(bound_claude_sid=OTHER_SID) is True

    assert [(line.levelname, line.getMessage().endswith(f"bound={OTHER_SID}")) for line in _woke_lines(caplog)] == [
        ("WARNING", True)]


@pytest.mark.parametrize(("record", "level", "bound"), [
    (Path(f"/records/{SLEPT_SID}.jsonl"), "INFO", SLEPT_SID),
    (Path(f"/records/{OTHER_SID}.jsonl"), "WARNING", OTHER_SID),
    (None, "WARNING", None),
])
def test_the_patrol_reads_the_conversation_from_the_record_the_tab_is_bound_to(
        monkeypatch, isolated_state, caplog, record, level, bound):
    caplog.set_level("INFO", logger="backend.sleep.sleep_mark")
    tab = Mark(monkeypatch, isolated_state, record=record)

    assert tab.clear() is True

    assert [(line.levelname, line.getMessage().endswith(f"bound={bound}")) for line in _woke_lines(caplog)] == [(level, True)]


def test_the_mark_that_comes_off_is_saved_to_the_file(monkeypatch, isolated_state):
    tab = Mark(monkeypatch, isolated_state)
    monkeypatch.setattr(sleep_mark, "save_sessions_meta", isolated_state.save_sessions_meta)

    assert tab.clear(bound_claude_sid=SLEPT_SID) is True

    assert json.loads(isolated_state.SESSION_META_PATH.read_text())[0]["sleep"] is None


def test_a_start_that_only_marks_the_claude_ready_leaves_the_mark(monkeypatch, isolated_state):
    """A failed launch, a withdrawn one and a re-attach call `mark_ready` too, and none of them is a claude that runs."""
    tab = Mark(monkeypatch, isolated_state)

    input_ready.mark_ready(tab.meta.id)

    assert tab.meta.sleep is not None
