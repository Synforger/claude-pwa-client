"""The load watch takes the stopped calls of one tab at a time out of the record C, drops the rows nobody can be woken
for, and loses no row the hook adds while it rewrites the record (`machine_load/blocked_store.py`,
`machine_load/blocked_rows.py`)."""
from __future__ import annotations

import json
import subprocess
import sys
import time

import backend.machine_load.blocked_store as store
from backend.machine_load.blocked_store import BLOCKED_FILE, put_back_blocked, take_blocked

#: What the agents' hook runs to add a row: the file opened to append and locked, as `load_line_store.add_blocked`
HOOK_ADD = """
import fcntl, json, sys
with open(sys.argv[1], "a", encoding="utf-8") as handle:
    fcntl.flock(handle, fcntl.LOCK_EX)
    handle.write(json.dumps({"tab": "ses_late", "command": "pytest", "cwd": "/w", "at": "t", "session_id": "c"}) + "\\n")
"""
#: How long the hook is given to reach the lock and wait at it
HOOK_START_SEC = 0.5


def _row(tab: str | None, command: str) -> dict:
    return {"at": "2026-12-07T19:00:00+09:00", "session_id": "conv", "tab": tab, "cwd": "/work", "command": command}


def _write(root, *rows: dict, extra: str = "") -> None:
    path = root / BLOCKED_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows) + extra, encoding="utf-8")


def _rows(root) -> list[dict]:
    return [json.loads(line) for line in (root / BLOCKED_FILE).read_text(encoding="utf-8").splitlines()]


def test_one_tab_is_taken_at_a_time_with_all_its_rows_oldest_first(tmp_path):
    _write(tmp_path, _row("ses_a", "pytest 1"), _row("ses_b", "make"), _row("ses_a", "pytest 2"))
    first = take_blocked(lambda tab: True, root=tmp_path)
    assert first.tab == "ses_a" and [row["command"] for row in first.taken] == ["pytest 1", "pytest 2"]
    assert _rows(tmp_path) == [_row("ses_b", "make")]
    second = take_blocked(lambda tab: True, root=tmp_path)
    assert second.tab == "ses_b" and _rows(tmp_path) == []
    assert take_blocked(lambda tab: True, root=tmp_path).tab is None


def test_rows_without_a_tab_to_wake_are_dropped_without_a_wake(tmp_path):
    _write(tmp_path, _row(None, "a"), _row("ses_gone", "b"), _row("ses_here", "c"), extra="not json\n")
    split = take_blocked(lambda tab: tab == "ses_here", root=tmp_path)
    assert split.tab == "ses_here" and split.dropped_count == 3 and _rows(tmp_path) == []


def test_only_rows_nobody_can_be_woken_for_are_dropped(tmp_path):
    _write(tmp_path, _row(None, "a"))
    split = take_blocked(lambda tab: True, root=tmp_path)
    assert split.tab is None and split.dropped_count == 1 and _rows(tmp_path) == []


def test_no_record_and_no_root_take_nothing(tmp_path, monkeypatch):
    assert take_blocked(lambda tab: True, root=tmp_path) is None
    assert not (tmp_path / BLOCKED_FILE).exists()                 # the watch does not create the record
    monkeypatch.delenv("AGENT_PLATFORM_ROOT", raising=False)
    assert take_blocked(lambda tab: True) is None


def test_a_wake_that_did_not_arrive_puts_its_rows_back(tmp_path):
    _write(tmp_path, _row("ses_a", "pytest"), _row("ses_b", "make"))
    split = take_blocked(lambda tab: True, root=tmp_path)
    put_back_blocked(split.taken, root=tmp_path)
    assert [row["tab"] for row in _rows(tmp_path)] == ["ses_b", "ses_a"]


def test_a_row_the_hook_adds_while_the_record_is_rewritten_is_kept(tmp_path, monkeypatch):
    _write(tmp_path, _row("ses_a", "pytest"), _row("ses_b", "make"))
    path = tmp_path / BLOCKED_FILE
    hooks = []
    split_rows = store.split_rows

    def split_while_the_hook_adds(lines, is_tab):
        hook = subprocess.Popen([sys.executable, "-c", HOOK_ADD, str(path)])
        hooks.append(hook)
        time.sleep(HOOK_START_SEC)
        assert hook.poll() is None                                # it waits for the watch's lock
        return split_rows(lines, is_tab)
    monkeypatch.setattr(store, "split_rows", split_while_the_hook_adds)
    take_blocked(lambda tab: True, root=tmp_path)
    assert hooks[0].wait(timeout=10) == 0
    assert [row["tab"] for row in _rows(tmp_path)] == ["ses_b", "ses_late"]
