"""The Bash calls a conversation is waiting for in the foreground: the calls of its last message that its record holds
without a result and that were not started in the background, and those of the sub-agents that message waits for.
Their shells run under claude like those of background commands, but the turn goes on only once they have returned,
so nothing has to wait for them (`tool_shells`).

Claude Code sends no further message before every foreground call of a message has returned, so a call still waited
for is in the last message (= the rows that share its `message.id`), and the record is read back only that far.

Used by `rollover.py`.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from backend.jsonl.jsonl_predicates import INTERRUPT_USER_RE, blocks_text, is_sidechain, is_user_prompt
from backend.rollover.tool_shells import ForegroundCall
from backend.routes.agent_messages import lines_from_the_end

_BASH_TOOL = "Bash"
_AGENT_TOOL = "Agent"
#: Where Claude Code keeps the records of a conversation's sub-agents, next to the record (`<record>/subagents/`)
_SUB_AGENTS = "subagents"
#: The file beside each sub-agent's record that names the call which started it (`toolUseId`)
_META_SUFFIX = ".meta.json"


@dataclass(frozen=True)
class ForegroundCalls:
    """The foreground Bash calls a conversation waits for, and whether every record they are read from was read
    (False = a record could not be read, so some foreground calls may be missing)."""
    calls: tuple[ForegroundCall, ...]
    is_complete: bool


@dataclass(frozen=True)
class _Waited:
    """What the last message of one record waits for: its Bash calls, and the ids of its sub-agent calls."""
    calls: list[ForegroundCall]
    agent_call_ids: list[str]


def foreground_calls(record: Path, now: float) -> ForegroundCalls:
    """The foreground Bash calls the conversation of `record` waits for, each with how long before `now` (unix
    seconds) the record wrote it, its sub-agents' included. A sub-agent started in the background is not waited for:
    its calls count as background commands. Blocking."""
    try:
        waited = _waited_in(record, now, sub_agent=False)
    except OSError:
        return ForegroundCalls(calls=(), is_complete=False)
    calls = list(waited.calls)
    agent_call_ids = list(waited.agent_call_ids)
    is_complete = True
    records: dict[str, Path] | None = None
    while agent_call_ids:
        if records is None:
            records = _sub_agent_records(record)
        sub_record = records.get(agent_call_ids.pop())
        if sub_record is None:
            is_complete = False
            continue
        try:
            waited = _waited_in(sub_record, now, sub_agent=True)
        except OSError:
            is_complete = False
            continue
        calls.extend(waited.calls)
        agent_call_ids.extend(waited.agent_call_ids)
    return ForegroundCalls(calls=tuple(calls), is_complete=is_complete)


def _waited_in(record: Path, now: float, *, sub_agent: bool) -> _Waited:
    """The foreground calls of the last message of `record` that have no result yet. The rows of a sub-agent's own
    record are all marked as a sub-agent's (`isSidechain`); in the conversation's record those rows are skipped.
    Raises OSError when the record cannot be read."""
    answered: set[str] = set()
    waited = _Waited(calls=[], agent_call_ids=[])
    last_message_id: str | None = None
    has_message = False
    for raw in lines_from_the_end(record):
        if b'"user"' not in raw and b'"assistant"' not in raw:
            continue
        try:
            row = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(row, dict) or (not sub_agent and is_sidechain(row)):
            continue
        if row.get("type") == "user":
            results = _blocks(row, "tool_result")
            answered.update(str(block.get("tool_use_id")) for block in results)
            if not results and _starts_a_turn(row):
                break
        elif row.get("type") == "assistant":
            message_id = (row.get("message") or {}).get("id")
            if not has_message:
                last_message_id, has_message = message_id, True
            elif message_id != last_message_id:
                break
            _add_waited(row, answered, now, waited)
    return waited


def _add_waited(row: dict, answered: set[str], now: float, waited: _Waited) -> None:
    """Add the calls of one assistant row that have no result and were not started in the background to `waited`."""
    at = _written_at(row)
    for block in _blocks(row, "tool_use"):
        given = block.get("input") or {}
        call_id = str(block.get("id"))
        if call_id in answered or given.get("run_in_background") not in (None, False):
            continue
        command = given.get("command")
        if block.get("name") == _BASH_TOOL and at is not None and isinstance(command, str):
            waited.calls.append(ForegroundCall(command=command, age_seconds=now - at))
        elif block.get("name") == _AGENT_TOOL:
            waited.agent_call_ids.append(call_id)


def _sub_agent_records(record: Path) -> dict[str, Path]:
    """The records of the conversation's sub-agents, by the id of the call that started each (from the file beside
    each record). A file that cannot be read is left out, so its sub-agent counts as not found."""
    found: dict[str, Path] = {}
    for meta in record.with_suffix("").joinpath(_SUB_AGENTS).rglob(f"*{_META_SUFFIX}"):
        try:
            call_id = json.loads(meta.read_text(encoding="utf-8")).get("toolUseId")
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(call_id, str):
            found[call_id] = meta.with_name(meta.name.removesuffix(_META_SUFFIX) + ".jsonl")
    return found


def _blocks(row: dict, kind: str) -> list[dict]:
    content = (row.get("message") or {}).get("content")
    if not isinstance(content, list):
        return []
    return [block for block in content if isinstance(block, dict) and block.get("type") == kind]


def _written_at(row: dict) -> float | None:
    """When the row was written (unix seconds); None when it does not say."""
    try:
        return datetime.fromisoformat(str(row.get("timestamp")).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _starts_a_turn(row: dict) -> bool:
    if is_user_prompt(row):
        return True
    content = (row.get("message") or {}).get("content")
    return row.get("type") == "user" and bool(INTERRUPT_USER_RE.match(blocks_text(content)))
