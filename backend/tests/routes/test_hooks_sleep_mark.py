"""The SessionStart hook takes the sleep mark off the tab of the claude that started (`routes/hooks.py`), at once and not at
the sleep patrol's next look. The pane's claude is a number the test gives; the screen's notice and the save are counted."""
from __future__ import annotations

import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import backend.jsonl.jsonl_watcher as jsonl_watcher
import backend.routes.hooks as hooks_router
import backend.sleep.sleep_mark as sleep_mark
import backend.sleep.sleep_sensors as sensors
from backend._common.state import SleepMark, register_session

SLEPT_SID = "7a1c9e2e-1111-2222-3333-444455556666"


class Start:
    """A sleeping tab and the SessionStart hook of its claude, with every read and every notice replaced."""

    def __init__(self, monkeypatch, isolated_state, tmp_path, *, asleep: bool = True):
        self.meta = register_session("agent_a", title="T")
        if asleep:
            self.meta.sleep = SleepMark(claude_sid=SLEPT_SID, record="/nonexistent/x.jsonl", slept_at=int(time.time()) - 3600)
        self.pane_looks, self.notices, self.saves = 0, 0, 0
        monkeypatch.setattr(jsonl_watcher, "_PERSIST_PATH", tmp_path / "bindings.json")
        monkeypatch.setattr(jsonl_watcher, "_bindings", {})
        monkeypatch.setattr(jsonl_watcher, "_confirmed_paths", {})
        monkeypatch.setattr(sleep_mark, "claude_pid_in_pane", self._pid_in_pane)
        monkeypatch.setattr(sleep_mark.sessions_overview, "notify", self._notify)
        monkeypatch.setattr(sleep_mark, "save_sessions_meta", self._save)
        monkeypatch.setattr(sensors, "_woken_at", {})

        async def refresh(_sid):
            return None

        monkeypatch.setattr(hooks_router.pty_discover, "refresh_tier", refresh)
        self.transcript = tmp_path / f"{SLEPT_SID}.jsonl"
        self.transcript.write_text("{}\n")
        app = FastAPI()
        app.include_router(hooks_router.router)
        self.client = TestClient(app)

    def _pid_in_pane(self, _sid: str) -> int:
        self.pane_looks += 1
        return 4242

    def _notify(self) -> None:
        self.notices += 1

    def _save(self) -> None:
        self.saves += 1

    def start(self, source: str):
        payload = {"hook_event_name": "SessionStart", "session_id": SLEPT_SID, "transcript_path": str(self.transcript),
                   "source": source}
        return self.client.post("/hooks/event", json=payload, headers={"X-PWA-SID": self.meta.id})


@pytest.mark.parametrize("source", ["startup", "resume", "clear", "compact"])
def test_a_claude_that_starts_takes_the_mark_off_its_tab_at_once(monkeypatch, isolated_state, tmp_path, caplog, source):
    caplog.set_level("INFO", logger="backend.sleep.sleep_mark")
    tab = Start(monkeypatch, isolated_state, tmp_path)

    response = tab.start(source)

    assert response.status_code == 200 and response.json()["pwa_sid"] == tab.meta.id
    assert tab.meta.sleep is None
    assert (tab.saves, tab.notices) == (1, 1)
    assert tab.meta.id in sensors._woken_at                               # once, by the hook's own `note_woken`
    woke = [record for record in caplog.records if record.getMessage().startswith("sleep: woke")]
    assert [record.levelname for record in woke] == ["INFO"]
    assert f"bound={SLEPT_SID}" in woke[0].getMessage()


@pytest.mark.parametrize("source", ["startup", "resume", "clear", "compact"])
def test_a_claude_that_starts_in_a_tab_without_a_mark_looks_at_nothing_and_saves_nothing(
        monkeypatch, isolated_state, tmp_path, caplog, source):
    tab = Start(monkeypatch, isolated_state, tmp_path, asleep=False)

    assert tab.start(source).status_code == 200

    assert (tab.pane_looks, tab.saves, tab.notices) == (0, 0, 0)
    assert not [record for record in caplog.records if record.getMessage().startswith("sleep: woke")]


def test_a_hook_whose_mark_could_not_be_taken_off_still_answers_and_logs_the_failure(
        monkeypatch, isolated_state, tmp_path, caplog):
    tab = Start(monkeypatch, isolated_state, tmp_path)

    def broken(_sid):
        raise OSError("tmux is not there")

    monkeypatch.setattr(sleep_mark, "claude_pid_in_pane", broken)

    response = tab.start("resume")

    assert response.status_code == 200 and response.json()["ok"] is True
    assert tab.meta.sleep is not None
    assert [record.levelname for record in caplog.records if "the sleep mark was not taken off" in record.getMessage()] == ["ERROR"]
