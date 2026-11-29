"""The Bash calls a conversation is waiting for in the foreground: the calls of the current turn that its record holds
without a result and that were not started in the background. Their shells run under claude like those of background
commands, but the turn goes on only once they have returned, so nothing has to wait for them (`tool_shells`).

Used by `rollover.py`.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from backend.jsonl.jsonl_predicates import INTERRUPT_USER_RE, blocks_text, is_sidechain, is_user_prompt
from backend.rollover.tool_shells import ForegroundCall
from backend.routes.agent_messages import lines_from_the_end

_BASH_TOOL = "Bash"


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


def foreground_calls(record: Path, now: float) -> list[ForegroundCall]:
    """The foreground Bash calls of the current turn that have no result yet, each with how long before `now` (unix
    seconds) the record wrote it. Empty when the record cannot be read. Blocking: the record is read back from its end
    to the start of the turn."""
    answered: set[str] = set()
    calls: list[ForegroundCall] = []
    try:
        for raw in lines_from_the_end(record):
            if b'"user"' not in raw and b'"tool_use"' not in raw:
                continue
            try:
                row = json.loads(raw)
            except ValueError:
                continue
            if not isinstance(row, dict) or is_sidechain(row):
                continue
            if row.get("type") == "user":
                results = _blocks(row, "tool_result")
                answered.update(str(block.get("tool_use_id")) for block in results)
                if not results and _starts_a_turn(row):
                    break
            elif row.get("type") == "assistant":
                at = _written_at(row)
                for block in _blocks(row, "tool_use"):
                    given = block.get("input") or {}
                    command = given.get("command")
                    if (block.get("name") == _BASH_TOOL and str(block.get("id")) not in answered and at is not None
                            and isinstance(command, str) and given.get("run_in_background") in (None, False)):
                        calls.append(ForegroundCall(command=command, age_seconds=now - at))
    except OSError:
        return []
    return calls
