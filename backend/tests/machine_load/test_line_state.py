"""`backend/machine_load/line_state.py`: the load watch's state is believed only while it is fresh."""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from backend.machine_load.line_config import LineConfig
from backend.machine_load.line_state import STATE_FILE, UNKNOWN, read_line_file, read_line_state, state_path

NOW = datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc).timestamp()


def _write(root, at_seconds_ago: float, state: str = "stop") -> None:
    path = root / STATE_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    at = datetime.fromtimestamp(NOW - at_seconds_ago, timezone.utc).astimezone().isoformat()
    path.write_text(json.dumps({"at": at, "state": state, "cores": 8}))


@pytest.mark.parametrize("state", ["under", "narrow", "stop"])
def test_a_fresh_file_gives_its_state(tmp_path, state):
    _write(tmp_path, 60, state)
    assert read_line_state(LineConfig(), now=NOW, root=tmp_path) == state


def test_a_file_as_old_as_stale_minutes_gives_unknown(tmp_path):
    _write(tmp_path, 180)
    assert read_line_state(LineConfig(stale_minutes=3), now=NOW, root=tmp_path) == UNKNOWN
    assert read_line_state(LineConfig(stale_minutes=4), now=NOW, root=tmp_path) == "stop"


@pytest.mark.parametrize("text", ["", "{", "[]", '{"state": "stop"}', '{"at": "yesterday", "state": "stop"}'])
def test_a_file_that_cannot_be_read_gives_unknown(tmp_path, text):
    (tmp_path / STATE_FILE).parent.mkdir(parents=True)
    (tmp_path / STATE_FILE).write_text(text)
    assert read_line_state(LineConfig(), now=NOW, root=tmp_path) == UNKNOWN


def test_an_unknown_state_a_missing_file_and_no_platform_root_give_unknown(tmp_path, monkeypatch):
    assert read_line_state(LineConfig(), now=NOW, root=tmp_path) == UNKNOWN
    _write(tmp_path, 10, "maybe")
    assert read_line_state(LineConfig(), now=NOW, root=tmp_path) == UNKNOWN
    monkeypatch.delenv("AGENT_PLATFORM_ROOT", raising=False)
    assert state_path() is None and read_line_state(LineConfig(), now=NOW) == UNKNOWN


def test_the_file_is_under_the_platform_root(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENT_PLATFORM_ROOT", str(tmp_path))
    assert state_path() == tmp_path / "state/platform/load-line.json"


def test_the_file_is_given_as_written_while_it_is_fresh(tmp_path):
    _write(tmp_path, 60, "narrow")
    written = read_line_file(LineConfig(), now=NOW, root=tmp_path)
    assert written is not None and written["state"] == "narrow" and written["cores"] == 8
    _write(tmp_path, 180, "narrow")
    assert read_line_file(LineConfig(), now=NOW, root=tmp_path) is None
