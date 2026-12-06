"""The operator's words in a conversation, for the next conversation of the same tab (= `<operator-last>` in the
envelope that starts it after a rollover). The closing session writes its own handover, which can miscopy what the
operator asked; the words themselves, taken from the record by the machine, let the next session check the handover
against them. Agents do not copy them.

What is carried: the last prompts the operator typed in the closed conversation, newest first, each with its time and
never cut, within the caps (`operator_last.max_count` / `max_bytes` in the config). When the bytes run out first, one
line says how many of the last prompts were left out.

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

#: The caps a config without `operator_last` gets (5 = the last ask with the corrections and additions just before it)
MAX_COUNT = 5
MAX_BYTES = 12 * 1024
#: The element that holds them in the start envelope
TAG = "operator-last"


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


def carried(words: list[tuple[str, str]], max_count: int = MAX_COUNT,
            max_bytes: int = MAX_BYTES) -> tuple[list[tuple[str, str]], int]:
    """The last `max_count` prompts to carry, newest first, and how many of them the bytes left out."""
    wanted = words[-max_count:] if max_count > 0 else []
    taken: list[tuple[str, str]] = []
    size = 0
    for item in reversed(wanted):
        weight = len(item[1].encode("utf-8"))
        if taken and size + weight > max_bytes:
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
    tail = [f"({left_out} older prompts left out by the size cap)"] if left_out else []
    return [f'<{TAG} order="newest first">', *said, *tail, f"</{TAG}>"]


def operator_last(record: Path | None) -> list[str]:
    """The `<operator-last>` lines for the conversation kept in `record`."""
    from backend._common import config  # noqa: PLC0415  (= read at the call, as the config may be read again)
    words = operator_words(record)
    if not words:
        return []
    caps = config.OPERATOR_LAST
    count, size = caps.get("max_count"), caps.get("max_bytes")
    taken, left_out = carried(words, count if isinstance(count, int) and count > 0 else MAX_COUNT,
                              size if isinstance(size, int) and size > 0 else MAX_BYTES)
    from backend.routes.rollover import _plain  # noqa: PLC0415  (= the same escaping as the rest of the envelope)
    return operator_last_lines(taken, left_out, _plain)
