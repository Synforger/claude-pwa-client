"""The window of messages cut from a tab's chained records (backend/jsonl/chain.py).

The screen opens a tab on the latest window and asks for the one before the oldest message it holds as the reader
goes up. The window is counted in messages, the bubbles and cards the screen draws, not in record rows: one message
takes from one row to dozens. Called by the history GET (routes.py) and the stream's replay
(routes/unified_stream.py).
"""
from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass

from backend.jsonl.chain import Segment
from backend.jsonl.events import jsonl_line_to_events
from backend.jsonl.jsonl_tail import rows_backward, rows_forward

# The event types the screen draws as a message of its own. Tool results, turn metadata and the like only change a
# message that is there. A `system` event draws one only when it marks a compaction.
_MESSAGE_EVENT_TYPES = frozenset({
    "assistant", "user_message", "task_notification", "system_error", "hook_error", "system_note", "attachment",
})


@dataclass(frozen=True)
class WindowRow:
    """One record row of a window: the events it becomes, and the position through the chain where it ends."""
    events: list[dict]
    end: int


@dataclass(frozen=True)
class MessageWindow:
    """Rows of the chain, oldest first, from `start` to `end`. `whole` says that no row before `end` is left out."""
    rows: list[WindowRow]
    start: int
    end: int
    whole: bool

    def reaches(self, position: int) -> bool:
        """Whether every row behind `position` is in the window."""
        return self.whole or self.start <= position

    def after(self, position: int | None) -> list[WindowRow]:
        """The rows behind `position`; all of them when it is None or points past the end."""
        if position is None or not 0 <= position <= self.end:
            return self.rows
        return [row for row in self.rows if row.end > position]


def read_window(segments: list[Segment], *, message_count: int, max_rows: int,
                before: int | None = None, language: str | None = None) -> MessageWindow:
    """The latest `message_count` messages of the chain, or those that come before position `before`.

    A row is taken whole or not at all, and the window starts at the first row of its oldest message, so the rows
    that follow an older message (its tool results) stay with that message in the window before. A window holds no
    more than `max_rows` rows once it has a message in it. Only the rows of the window and the one that ends it are
    read. Blocking: the records are read from disk.
    """
    if not segments:
        return MessageWindow([], 0, before or 0, True)
    newest_first: list[WindowRow] = []
    starts: list[int] = []
    messages: set[tuple[str, object]] = set()
    kept_count = 0  # rows up to the oldest one that belongs to a message
    end = segments[-1].base if before is None else before
    for position, (row, start) in enumerate(_rows_newest_first(segments, before, language)):
        if before is None and position == 0:
            end = row.end
        found = {key for event in row.events if (key := _message_key(event, row.end)) is not None}
        one_too_many = len(messages) >= message_count and bool(found - messages)
        if messages and (one_too_many or len(newest_first) >= max_rows):
            if one_too_many:  # the rows behind the oldest message kept belong to the window before
                del newest_first[kept_count:], starts[kept_count:]
            return MessageWindow(newest_first[::-1], starts[-1], end, False)
        newest_first.append(row)
        starts.append(start)
        if found:
            messages |= found
            kept_count = len(newest_first)
    return MessageWindow(newest_first[::-1], segments[0].base, end, True)


def first_message_position(segment: Segment, language: str | None = None) -> int | None:
    """Where the first message of one conversation's record ends, as a position through the chain; None when the
    record holds no message. Only the head of the record is read."""
    for text, end in rows_forward(segment.path):
        if any(_message_key(event, end) is not None for event in _events(text, language)):
            return segment.base + end
    return None


def conversation_starts(segments: list[Segment], language: str | None = None) -> list[tuple[int, int | None]]:
    """Where each conversation that follows another one in the chain starts, oldest first, as (position of its first
    message, when the one before it ended in unix seconds). A conversation with no message yet is left out."""
    starts = []
    for previous, segment in zip(segments, segments[1:]):
        position = first_message_position(segment, language)
        if position is not None:
            starts.append((position, previous.ended_at))
    return starts


def _rows_newest_first(segments: list[Segment], before: int | None,
                       language: str | None) -> Iterator[tuple[WindowRow, int]]:
    """The rows of the chain that end before `before`, newest first, each with the position where it starts."""
    for segment in reversed(segments):
        limit = None if before is None else before - segment.base - 1
        if limit is not None and limit <= 0:
            continue
        for text, start, end in rows_backward(segment.path, limit):
            yield WindowRow(_events(text, language), segment.base + end), segment.base + start


def _events(text: str, language: str | None) -> list[dict]:
    try:
        row = json.loads(text)
    except json.JSONDecodeError:
        return []
    return jsonl_line_to_events(row, language)


def _message_key(event: dict, row_end: int) -> tuple[str, object] | None:
    """What names the message an event draws (rows of one reply share its uuid); None when it draws none."""
    kind = event.get("type")
    compaction = kind == "system" and event.get("subtype") == "compact_boundary"
    if not compaction and kind not in _MESSAGE_EVENT_TYPES:
        return None
    return kind, event.get("uuid") or row_end
