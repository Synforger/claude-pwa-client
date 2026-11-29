"""Which Bash calls a conversation's record waits for in the foreground (`backend/rollover/foreground_calls.py`)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from backend.rollover.foreground_calls import foreground_calls
from backend.rollover.tool_shells import ForegroundCall

NOW = datetime(2026, 1, 2, 12, 0, 0, tzinfo=timezone.utc).timestamp()


def _prompt(text: str = "build it") -> dict:
    return {"type": "user", "message": {"role": "user", "content": text}}


def _call(call_id: str, command: str, second: int = 50, name: str = "Bash", **given) -> dict:
    return {"type": "assistant", "timestamp": f"2026-01-02T11:59:{second:02d}.000Z", "message": {"content": [
        {"type": "tool_use", "id": call_id, "name": name, "input": {"command": command, **given}}]}}


def _result(call_id: str) -> dict:
    return {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": call_id, "content": "ok"}]}}


def _read(tmp_path: Path, *rows: dict) -> list[ForegroundCall]:
    record = tmp_path / "record.jsonl"
    record.write_text("".join(json.dumps(row) + "\n" for row in rows))
    return foreground_calls(record, NOW)


def test_a_call_without_a_result_is_waited_for_since_it_was_written(tmp_path):
    assert _read(tmp_path, _prompt(), _call("a", "sleep 9", second=49)) == [ForegroundCall("sleep 9", 11.0)]


def test_a_call_that_returned_is_not_waited_for(tmp_path):
    rows = (_prompt(), _call("a", "make"), _call("b", "sleep 9"), _result("a"))
    assert [call.command for call in _read(tmp_path, *rows)] == ["sleep 9"]


@pytest.mark.parametrize("flag, waited", [(False, True), (None, True), (True, False), ("true", False)])
def test_a_call_started_in_the_background_is_not_waited_for(tmp_path, flag, waited):
    assert bool(_read(tmp_path, _prompt(), _call("a", "make", run_in_background=flag))) is waited


@pytest.mark.parametrize("row", [
    _call("a", "tail -f x", name="Monitor"),
    {**_call("a", "make"), "isSidechain": True},                   # a sub-agent's call
    {key: value for key, value in _call("a", "make").items() if key != "timestamp"},
])
def test_other_rows_are_not_waited_for(tmp_path, row):
    assert _read(tmp_path, _prompt(), row) == []


@pytest.mark.parametrize("next_turn", [_prompt("stop that"), _prompt("[Request interrupted by user]")])
def test_a_call_of_an_earlier_turn_is_not_waited_for(tmp_path, next_turn):
    assert _read(tmp_path, _prompt(), _call("a", "make"), next_turn) == []


def test_a_row_the_harness_wrote_does_not_end_the_turn(tmp_path):
    skill = {**_prompt("Base directory for this skill: /x"), "isMeta": True}
    assert [call.command for call in _read(tmp_path, _prompt(), _call("a", "make"), skill)] == ["make"]


def test_a_record_that_cannot_be_read_holds_no_call(tmp_path):
    assert foreground_calls(tmp_path / "gone.jsonl", NOW) == []
