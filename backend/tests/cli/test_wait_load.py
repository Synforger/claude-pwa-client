"""`tabs wait-load` adds one row of kind `wait` to the record of stopped calls only when waiting helps, and says what it
did in every case of the table (`backend/cli/wait_load.py`)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import pytest

from backend.cli import tabs, wait_load
from backend.machine_load.blocked_store import BLOCKED_FILE
from backend.machine_load.line_state import STATE_FILE

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
NOW = 1_800_000_000.0
TAB = "ses_waiter"


def _env(root: Path, **extra: str) -> dict[str, str]:
    return {"AGENT_PLATFORM_ROOT": str(root), "PWA_SID": TAB, **extra}


def _state(root: Path, state: str, *, at: float = NOW) -> None:
    """The load watch's state file with `state`, written at `at`."""
    path = root / STATE_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"at": datetime.fromtimestamp(at).astimezone().isoformat(timespec="seconds"),
                                "state": state}), encoding="utf-8")


def _rows(root: Path) -> list[dict]:
    path = root / BLOCKED_FILE
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def test_without_a_platform_root_it_is_an_error_and_adds_nothing(tmp_path, capsys):
    assert wait_load.run(["pytest -n 8"], {"PWA_SID": TAB}, now=NOW) == 1
    assert "AGENT_PLATFORM_ROOT" in capsys.readouterr().err
    assert not (tmp_path / BLOCKED_FILE).exists()


def test_under_the_line_it_says_to_run_now_and_adds_nothing(tmp_path, capsys):
    _state(tmp_path, "under")
    assert wait_load.run(["pytest -n 8"], _env(tmp_path), now=NOW) == 0
    assert wait_load.IS_UNDER in capsys.readouterr().out
    assert _rows(tmp_path) == []


@pytest.mark.parametrize("state", ["narrow", "stop"])
def test_above_the_line_it_adds_a_row_of_kind_wait(tmp_path, capsys, monkeypatch, state):
    _state(tmp_path, state)
    monkeypatch.chdir(tmp_path)
    assert wait_load.run(["run the e2e suite"], _env(tmp_path), now=NOW) == 0
    assert wait_load.ASKED in capsys.readouterr().out
    (row,) = _rows(tmp_path)
    assert row == {"at": row["at"], "session_id": None, "tab": TAB, "cwd": os.getcwd(), "command": "run the e2e suite",
                   "kind": "wait"}


@pytest.mark.parametrize("written", [None, "stale"])
def test_a_state_that_says_nothing_about_now_adds_a_row(tmp_path, written):
    if written == "stale":
        _state(tmp_path, "under", at=NOW - 3600)
    assert wait_load.run(["build"], _env(tmp_path), now=NOW) == 0
    assert [row["command"] for row in _rows(tmp_path)] == ["build"]


def test_the_same_sentence_of_the_same_tab_is_not_added_twice(tmp_path, capsys):
    _state(tmp_path, "stop")
    assert wait_load.run(["build"], _env(tmp_path), now=NOW) == 0
    capsys.readouterr()
    assert wait_load.run(["build"], _env(tmp_path), now=NOW) == 0
    assert wait_load.ALREADY_ASKED in capsys.readouterr().out
    assert len(_rows(tmp_path)) == 1


def test_another_sentence_or_another_tab_is_added(tmp_path):
    _state(tmp_path, "stop")
    wait_load.run(["build"], _env(tmp_path), now=NOW)
    wait_load.run(["test"], _env(tmp_path), now=NOW)
    wait_load.run(["build"], _env(tmp_path, PWA_SID="ses_other"), now=NOW)
    assert [(row["tab"], row["command"]) for row in _rows(tmp_path)] == [(TAB, "build"), (TAB, "test"),
                                                                           ("ses_other", "build")]


def test_a_sentence_that_is_not_one_word_group_is_a_usage_error(tmp_path, capsys):
    _state(tmp_path, "stop")
    assert wait_load.run([], _env(tmp_path), now=NOW) == 1
    assert wait_load.run(["  "], _env(tmp_path), now=NOW) == 1
    assert wait_load.run(["a", "b"], _env(tmp_path), now=NOW) == 1
    assert capsys.readouterr().err.count("使い方:") == 3 and _rows(tmp_path) == []


def test_without_a_tab_it_is_an_error(tmp_path, capsys):
    _state(tmp_path, "stop")
    assert wait_load.run(["build"], {"AGENT_PLATFORM_ROOT": str(tmp_path)}, now=NOW) == 1
    assert "PWA_SID" in capsys.readouterr().err and _rows(tmp_path) == []


def test_a_long_sentence_is_cut_to_the_length_kept_and_the_same_long_sentence_is_still_the_same(tmp_path):
    _state(tmp_path, "stop")
    long = "x" * (wait_load.SENTENCE_CHARS + 50)
    wait_load.run([long], _env(tmp_path), now=NOW)
    wait_load.run([long], _env(tmp_path), now=NOW)
    (row,) = _rows(tmp_path)
    assert row["command"] == "x" * wait_load.SENTENCE_CHARS


def test_it_adds_with_the_lock_the_hook_takes_and_loses_no_row_of_a_hook(tmp_path):
    _state(tmp_path, "stop")
    path = tmp_path / BLOCKED_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"tab": "ses_hook", "command": "pytest", "cwd": "/w", "at": "t", "session_id": "c"}) + "\n")
    import fcntl
    with open(path, "a", encoding="utf-8") as hook:
        fcntl.flock(hook, fcntl.LOCK_EX)
        asker = threading.Thread(target=wait_load.run, args=(["build"], _env(tmp_path)), kwargs={"now": NOW})
        asker.start()
        time.sleep(0.3)
        assert [row["tab"] for row in _rows(tmp_path)] == ["ses_hook"]   # the ask waits for the hook's lock
        hook.write(json.dumps({"tab": "ses_hook", "command": "make", "cwd": "/w", "at": "t", "session_id": "c"}) + "\n")
        hook.flush()
    asker.join(timeout=10)
    assert [row["command"] for row in _rows(tmp_path)] == ["pytest", "make", "build"]


def test_the_module_runs_as_a_command_of_its_own(tmp_path):
    _state(tmp_path, "stop", at=time.time())
    result = subprocess.run([sys.executable, "-m", "backend.cli.wait_load", "after the load"], cwd=REPO_ROOT,
                            env={**os.environ, **_env(tmp_path)}, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0 and wait_load.ASKED in result.stdout
    assert [row["command"] for row in _rows(tmp_path)] == ["after the load"]


def test_a_sentence_of_several_lines_is_kept_as_written(tmp_path):
    _state(tmp_path, "stop")
    wait_load.run(["  first\n  second  "], _env(tmp_path), now=NOW)
    assert [row["command"] for row in _rows(tmp_path)] == ["first\n  second"]


def test_tabs_hands_the_words_to_it(monkeypatch):
    got = []
    monkeypatch.setattr(wait_load, "run", lambda words: got.append(words) or 0)
    assert tabs.main(["wait-load", "流し直す"]) == 0
    assert got == [["流し直す"]]
