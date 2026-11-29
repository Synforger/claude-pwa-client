"""Which Bash calls a conversation's record waits for in the foreground (`backend/rollover/foreground_calls.py`)."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from backend.rollover.foreground_calls import ForegroundCalls, foreground_calls
from backend.rollover.tool_shells import ForegroundCall

NOW = datetime(2026, 1, 2, 12, 0, 0, tzinfo=timezone.utc).timestamp()


def _prompt(text: str = "build it") -> dict:
    return {"type": "user", "message": {"role": "user", "content": text}}


def _call(call_id: str, command: str, second: int = 50, name: str = "Bash", message: str | None = None,
          **given) -> dict:
    return {"type": "assistant", "timestamp": f"2026-01-02T11:59:{second:02d}.000Z", "message": {"id": message,
            "content": [{"type": "tool_use", "id": call_id, "name": name, "input": {"command": command, **given}}]}}


def _agent(call_id: str, message: str | None = None, **given) -> dict:
    """A call that starts a sub-agent."""
    row = _call(call_id, "", name="Agent", message=message, **given)
    row["message"]["content"][0]["input"] = {"prompt": "look into it", **given}
    return row


def _write(record: Path, *rows: dict) -> Path:
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text("".join(json.dumps(row) + "\n" for row in rows))
    return record


def _sub_agent(record: Path, call_id: str, *rows: dict, name: str = "agent-a1") -> None:
    """The record of the sub-agent that the call `call_id` of `record` started, and the file that names the call."""
    folder = record.with_suffix("") / "subagents"
    _write(folder / f"{name}.jsonl", *({**row, "isSidechain": True} for row in rows))
    (folder / f"{name}.meta.json").write_text(json.dumps({"agentType": "general-purpose", "toolUseId": call_id}))


def _result(call_id: str) -> dict:
    return {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": call_id, "content": "ok"}]}}


def _read(tmp_path: Path, *rows: dict) -> list[ForegroundCall]:
    found = foreground_calls(_write(tmp_path / "record.jsonl", *rows), NOW)
    assert found.is_complete
    return list(found.calls)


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


def test_a_call_of_an_earlier_message_is_not_waited_for(tmp_path):
    rows = (_prompt(), _call("a", "make", message="msg_1"), _call("b", "sleep 9", message="msg_2"),
            _call("c", "ls", message="msg_2"), _result("c"))
    assert [call.command for call in _read(tmp_path, *rows)] == ["sleep 9"]


def test_a_record_that_cannot_be_read_holds_no_call_and_says_so(tmp_path):
    found = foreground_calls(tmp_path / "gone.jsonl", NOW)
    assert found.calls == () and not found.is_complete


def test_the_calls_of_a_sub_agent_the_conversation_waits_for_are_waited_for(tmp_path):
    record = _write(tmp_path / "record.jsonl", _prompt(), _agent("t1"))
    _sub_agent(record, "t1", _prompt("look into it"), _call("s1", "make", message="m1"),
               _call("s2", "task ci", second=55, message="m2"))
    found = foreground_calls(record, NOW)
    assert found == ForegroundCalls(calls=(ForegroundCall("task ci", 5.0),), is_complete=True)


def test_a_sub_agent_of_a_sub_agent_is_read_too(tmp_path):
    record = _write(tmp_path / "record.jsonl", _prompt(), _agent("t1"))
    _sub_agent(record, "t1", _prompt("look into it"), _agent("t2"))
    _sub_agent(record, "t2", _prompt("look deeper"), _call("s1", "make"), name="agent-a2")
    assert [call.command for call in foreground_calls(record, NOW).calls] == ["make"]


@pytest.mark.parametrize("rows", [
    (_prompt(), _agent("t1", run_in_background=True)),       # started in the background: its calls run on their own
    (_prompt(), _agent("t1"), _result("t1")),                # it has returned
])
def test_the_calls_of_a_sub_agent_not_waited_for_are_not_read(tmp_path, rows):
    record = _write(tmp_path / "record.jsonl", *rows)
    _sub_agent(record, "t1", _prompt("look into it"), _call("s1", "make"))
    assert foreground_calls(record, NOW) == ForegroundCalls(calls=(), is_complete=True)


@pytest.mark.parametrize("meta", [None, "not json", json.dumps({"toolUseId": "t1"})])
def test_a_sub_agent_whose_record_cannot_be_read_is_said_to_be_missing(tmp_path, meta):
    record = _write(tmp_path / "record.jsonl", _prompt(), _call("a", "sleep 9", message="m1"), _agent("t1", "m1"))
    if meta is not None:      # the file naming the call, without the sub-agent's record beside it
        folder = record.with_suffix("") / "subagents"
        folder.mkdir(parents=True)
        (folder / "agent-a1.meta.json").write_text(meta)
    found = foreground_calls(record, NOW)
    assert [call.command for call in found.calls] == ["sleep 9"] and not found.is_complete
