"""The operator's words in a conversation, for the next conversation of the same tab (= `<operator-last>` in the
envelope that starts it after a rollover). The closing session writes its own handover, which can miscopy what the
operator asked; the words themselves, taken from the record by the machine, let the next session check the handover
against them. Agents do not copy them.

What is carried: every prompt the operator typed in the closed conversation whose route is not `done`, and the last
`LAST_COUNT` whatever their route, each with its time and never cut. The routes are those the closing session wrote
(`journal/<date>/session-NN-operator-words.jsonl` and `session-NN-operator-routes.txt` in the tab's tier folder: one
line `<n> <route>` per numbered prompt); when there are none (= a conversation cut before its close), no prompt counts
as done. Over the caps (`operator_last.max_count` / `max_bytes` in the config), the newest go in first and one line
says how many were left out.

The same reading as `--operator-said` (`agent_messages.last_operator_text`): only what a person typed at the terminal,
including what was typed while Claude was at work; the other tabs' messages, the client's notices and the background
notices are not the operator's. Used by `routes/rollover.py`.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Callable

from backend.jsonl.jsonl_predicates import CLIENT_OPENINGS, unwrap_pasted
from backend.routes.agent_messages import _after_messages, entered_text, lines_from_the_end

logger = logging.getLogger(__name__)

#: The last prompts carried whatever their route
LAST_COUNT = 3
#: The caps a config without `operator_last` gets
MAX_COUNT = 30
MAX_BYTES = 12 * 1024
#: The element that holds them in the start envelope
TAG = "operator-last"
#: The date folders of the journal read for routes (= newest first; a conversation spans a day or two)
_JOURNAL_DAYS = 3
_DONE = "done"


def operator_words(record: Path | None) -> list[tuple[str, str]]:
    """`(time, words)` of every prompt the operator typed in `record`, oldest first. → [] when it cannot be read."""
    found: list[tuple[str, str]] = []
    if record is None:
        return found
    try:
        for raw in lines_from_the_end(record):
            if b'"user"' not in raw and b"queued_command" not in raw:
                continue
            try:
                row = json.loads(raw)
            except ValueError:
                continue
            text = entered_text(row) if isinstance(row, dict) else None
            words = _after_messages(unwrap_pasted(text).strip()) if text and text.strip() else ""
            if words and not words.startswith(CLIENT_OPENINGS):
                found.append((str(row.get("timestamp") or ""), words))
    except OSError:
        logger.warning("rollover: the record to take the operator's words from could not be read: %s", record)
    return found[::-1]


def done_times(tier_folder: Path, conversation: str) -> set[str]:
    """The times of the prompts of `conversation` (= its record's name) that the closing session routed only to `done`."""
    done: set[str] = set()
    days = sorted((tier_folder / "journal").glob("*/"), reverse=True)[:_JOURNAL_DAYS]
    for words_file in (path for day in days for path in sorted(day.glob("session-*-operator-words.jsonl"))):
        try:
            rows = [json.loads(line) for line in words_file.read_text(encoding="utf-8").splitlines() if line.strip()]
            routes_file = words_file.with_name(words_file.name.replace("-operator-words.jsonl", "-operator-routes.txt"))
            routes = routes_file.read_text(encoding="utf-8").splitlines() if routes_file.is_file() else []
        except (OSError, ValueError):
            continue
        to: dict[int, set[str]] = {}
        for line in routes:
            number, _, route = line.strip().partition(" ")
            if number.isdigit() and route:
                to.setdefault(int(number), set()).add(route.strip())
        for number, row in enumerate(rows, start=1):
            if isinstance(row, dict) and row.get("session") == conversation and to.get(number) == {_DONE}:
                done.add(str(row.get("ts") or ""))
    return done


def carried(words: list[tuple[str, str]], done: set[str], max_count: int = MAX_COUNT,
            max_bytes: int = MAX_BYTES) -> tuple[list[tuple[str, str]], int]:
    """The prompts to carry, newest first, and how many that should have gone were left out by the caps."""
    wanted = [item for index, item in enumerate(words) if index >= len(words) - LAST_COUNT or item[0] not in done]
    taken: list[tuple[str, str]] = []
    size = 0
    for item in reversed(wanted):
        weight = len(item[1].encode("utf-8"))
        if len(taken) >= max_count or (taken and size + weight > max_bytes):
            break
        taken.append(item)
        size += weight
    return taken, len(wanted) - len(taken)


def _local(time: str) -> str:
    try:
        return datetime.fromisoformat(time.replace("Z", "+00:00")).astimezone().isoformat(timespec="seconds")
    except ValueError:
        return time


def operator_last_lines(words: list[tuple[str, str]], left_out: int, plain: Callable[[str], str]) -> list[str]:
    """The `<operator-last>` element (newest first, each made `plain` so it cannot close the envelope). → [] when there
    are no words (= no element)."""
    if not words:
        return []
    said = [f'<said at="{_local(time)}">\n{plain(text)}\n</said>' for time, text in words]
    tail = [f"({left_out} older prompts left out by the caps)"] if left_out else []
    return [f'<{TAG} order="newest first">', *said, *tail, f"</{TAG}>"]


def operator_last(session_id: str, record: Path | None) -> list[str]:
    """The `<operator-last>` lines for the conversation of tab `session_id` kept in `record`."""
    from backend._common import config  # noqa: PLC0415  (= read at the call, as the config may be read again)
    from backend.terminal.tab_memo import tier_folder  # noqa: PLC0415
    words = operator_words(record)
    if not words:
        return []
    try:
        done = done_times(tier_folder(session_id), record.stem) if record is not None else set()
    except ValueError:
        done = set()
    caps = config.OPERATOR_LAST
    count, size = caps.get("max_count"), caps.get("max_bytes")
    taken, left_out = carried(words, done, count if isinstance(count, int) and count > 0 else MAX_COUNT,
                              size if isinstance(size, int) and size > 0 else MAX_BYTES)
    from backend.routes.rollover import _plain  # noqa: PLC0415  (= the same escaping as the rest of the envelope)
    return operator_last_lines(taken, left_out, _plain)
