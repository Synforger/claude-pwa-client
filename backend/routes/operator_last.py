"""The operator's words in a conversation, for the next conversation of the same tab (= `<operator-last>` in the
envelope that starts it after a rollover). The closing session writes its own handover, which can miscopy what the
operator asked; the words themselves, taken from the record by the machine, let the next session check the handover
against them. Agents do not copy them.

What is carried: every prompt the operator typed in the closed conversation that its journal does not hold, each with
its time and never cut. The closing session numbers the prompts it took (`journal/<date>/session-NN-operator-words.jsonl`
in the tab's tier folder, numbered from 1 in its order) and lists them under `## 言われた事` in `session-NN.md` as
`- <n>. <HH:MM> 「…」 → …`; the next session reads that journal in full, so those prompts are not carried again. What
arrived after the close, and every prompt of a conversation cut before its close (= no journal), is. Over the caps
(`operator_last.max_count` / `max_bytes` in the config), the newest go in first and one line says how many were left
out.

The same reading as `--operator-said` (`agent_messages.last_operator_text`) and the rollover's watch, which all read the
operator's words with `jsonl_predicates.operator_words_in`: what a person typed at the terminal, including what was
typed while Claude was at work, the words after the client's envelopes at a prompt's head and the answers to tickets;
the other tabs' messages, the client's notices, the background notices and the commands run with `!` are not the
operator's. Used by `routes/rollover.py`.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Callable

from backend.jsonl.jsonl_predicates import operator_words_in
from backend.routes.agent_messages import entered_text, lines_from_the_end

logger = logging.getLogger(__name__)

#: The caps a config without `operator_last` gets
MAX_COUNT = 30
MAX_BYTES = 12 * 1024
#: The element that holds them in the start envelope
TAG = "operator-last"
#: The date folders of the journal read (= newest first; a conversation spans a day or two)
_JOURNAL_DAYS = 3
#: The journal's section that lists the operator's words, and one numbered line of it
SAID_HEADING = "## 言われた事"
_SAID_LINE = re.compile(r"^- (\d+)\.")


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
            words = operator_words_in(text) if text else ""
            if words:
                found.append((str(row.get("timestamp") or ""), words))
    except OSError:
        logger.warning("rollover: the record to take the operator's words from could not be read: %s", record)
    return found[::-1]


def said_numbers(journal: str) -> set[int]:
    """The numbers listed under `## 言われた事` in a journal's text (= a heading may go on with `(= …)`)."""
    numbers: set[int] = set()
    inside = False
    for line in journal.splitlines():
        if line.startswith("## "):
            inside = line.startswith(SAID_HEADING)
        elif inside and (found := _SAID_LINE.match(line)):
            numbers.add(int(found.group(1)))
    return numbers


def journaled_times(tier_folder: Path, conversation: str) -> set[str]:
    """The times of the prompts of `conversation` (= its record's name) that its closing journal lists."""
    taken: set[str] = set()
    days = sorted((tier_folder / "journal").glob("*/"), reverse=True)[:_JOURNAL_DAYS]
    for words_file in (path for day in days for path in sorted(day.glob("session-*-operator-words.jsonl"))):
        journal = words_file.with_name(words_file.name.replace("-operator-words.jsonl", ".md"))
        try:
            rows = [json.loads(line) for line in words_file.read_text(encoding="utf-8").splitlines() if line.strip()]
            listed = said_numbers(journal.read_text(encoding="utf-8")) if journal.is_file() else set()
        except (OSError, ValueError):
            continue
        for number, row in enumerate(rows, start=1):
            if isinstance(row, dict) and row.get("session") == conversation and number in listed:
                taken.add(str(row.get("ts") or ""))
    return taken


def carried(words: list[tuple[str, str]], journaled: set[str], max_count: int = MAX_COUNT,
            max_bytes: int = MAX_BYTES) -> tuple[list[tuple[str, str]], int]:
    """The prompts to carry (= not in the journal), newest first, and how many of them the caps left out."""
    wanted = [item for item in words if item[0] not in journaled]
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
        journaled = journaled_times(tier_folder(session_id), record.stem) if record is not None else set()
    except ValueError:
        journaled = set()
    caps = config.OPERATOR_LAST
    count, size = caps.get("max_count"), caps.get("max_bytes")
    taken, left_out = carried(words, journaled, count if isinstance(count, int) and count > 0 else MAX_COUNT,
                              size if isinstance(size, int) and size > 0 else MAX_BYTES)
    from backend.routes.rollover import _plain  # noqa: PLC0415  (= the same escaping as the rest of the envelope)
    return operator_last_lines(taken, left_out, _plain)
