"""What the push to the operator's device may tell: what is left for the operator to do in a book now (a question, a do, a review, a bundle of
proposals), each with a key that names it for good, and which of them are new (not marked yet). What is only to be looked at (the changes
a tab made on its own, the rows that were done for the operator) is told on the screen alone. Pure. Used by `doors/push_look.py`.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from backend.deck.vocabulary import Level, State

# The mark that says a book was looked at once: what was in it then is marked without being told (the first look must not send a
# whole book's old rows as if they had just come).
BASELINE_KEY = "baseline"
# The bundle of provisional rows that are in no proposal has no id.
LOOSE_BUNDLE = "loose"
# The length of the mark of the question a task asks, in the key of its line (`turn_key`).
QUESTION_MARK_LENGTH = 12


@dataclass(frozen=True, slots=True)
class PushLine:
    """One thing to tell: the key that names it (the same thing has the same key at every look) and the title that is shown."""

    key: str
    title: str


def turn_key(book: str, row: Mapping[str, Any], waiting_since: str | None = None) -> str:
    """The key of an open question in the marks: `turn:<book>:<id>` for a request made for the operator, and for a task that waits on them the
    same with a short mark of the question it asks now (its words and its day), so that a second question on the same task is told again. A row in
    review carries a mark of what it was put out with and when (`waiting_since`), so that one put out again is told again and a write of its other fields is not."""
    key = f"turn:{book}:{row['id']}"
    if row.get("state") == State.REVIEW.value:
        put_out = f"{row.get('review_note') or ''}\n{waiting_since or ''}"
        return f"{key}:review:{hashlib.sha256(put_out.encode('utf-8')).hexdigest()[:QUESTION_MARK_LENGTH]}"
    if row.get("level") != Level.TASK.value:
        return key
    asked = f"{row.get('wait_condition') or ''}\n{row.get('question_due') or ''}"
    return f"{key}:{hashlib.sha256(asked.encode('utf-8')).hexdigest()[:QUESTION_MARK_LENGTH]}"


def turn_title(row: Mapping[str, Any]) -> str:
    """What a line of an open question shows: the question a task asks (its `wait_condition`), else the row's title (a request made for the
    operator is titled with its question). A row in review shows its title."""
    asks = row.get("level") == Level.TASK.value and row.get("state") != State.REVIEW.value
    return (row.get("wait_condition") or row["title"]) if asks else row["title"]


def turn_lines(book: str, your_turn: Mapping[str, Any]) -> list[PushLine]:
    """The lines of the picture of "your turn" (`doors/your_turn.py`, which says what waits for the operator): the open rows, then
    the bundles of proposals, in its order."""
    lines = [PushLine(turn_key(book, row["item"], row.get("waiting_since")), turn_title(row["item"])) for row in your_turn["open"]]
    for bundle in your_turn["proposals"]:
        title = bundle["summary"] or (bundle["entries"][0]["item"]["title"] if bundle["entries"] else bundle["name"])
        lines.append(PushLine(f"proposal:{book}:{LOOSE_BUNDLE if bundle['id'] is None else bundle['id']}", title))
    return lines


def new_lines(lines: Sequence[PushLine], marked: set[str]) -> list[PushLine]:
    """The lines whose key is not marked, in the order given."""
    return [line for line in lines if line.key not in marked]
